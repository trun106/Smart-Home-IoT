"""Route requests and execute only plans validated against the current registry."""

import re
from time import perf_counter

from app.ai.grounding import PRIOR_OFF, contextual_plan, ground_for_model, suggestion
from app.ai.language import AFTER, DENIED, GROUP, POWER_RE, SPLIT, fold, pattern
from app.ai.planner import Plan, Step
from app.ai.timing import request_trace, span
from app.schemas import CommandResponse, UserIntent, utc_now
from app.services.commands import CommandError

ATOMIC_LIMITS = {"temperature": (-40, 85), "humidity": (0, 100), "light": (0, 4095)}
STATUS_QUESTION = re.compile(r"^(?:is|are|was|were|did|does|has|have)\b|\b(?:status|trang thai)\b")
ALTERNATIVE = pattern(("or", "hoac", "hay la"))
DEFERRED = pattern(("whenever", "unless", "tru khi", "every time", "moi khi", "tomorrow", "at noon", "in an hour"))


def clarify(message="Specify an available room, device and supported action."):
    return CommandResponse(success=False, needs_clarification=True, message=message)


async def route_text(orchestrator, text, source, *, cloud_only=False):
    trace = {"route": "rejected", "llm_calls": 0, "timings_ms": {}}
    reset = request_trace.set(trace)
    started = perf_counter()
    try:
        response = await _route(orchestrator, text, source, trace, cloud_only)
    finally:
        trace["timings_ms"]["total"] = round((perf_counter() - started) * 1000, 3)
        request_trace.reset(reset)
    response.trace = trace
    response.reasoning.append(f"{trace['route']} in {trace['timings_ms']['total']:.2f} ms.")
    return response


async def _route(o, text, source, trace, cloud_only):
    with span("routing"):
        grammar = o.language
        normalized = grammar.normalize(text)
        prior = o.memory.buffer.last_actionable_turn()
        if DENIED.search(normalized) or DEFERRED.search(normalized):
            return CommandResponse(success=False, message="Unsupported, deferred or negated request.")
        if ALTERNATIVE.search(normalized):
            return clarify("Choose one target or operation.")
        state_question = STATUS_QUESTION.search(normalized) and POWER_RE.search(normalized)
        short_question = normalized.endswith(" khong") and not normalized.endswith(" duoc khong") and (
            not normalized.startswith(("ban co the", "co the", "lieu ban"))
        )
        if not (SPLIT.search(normalized) or AFTER.search(normalized)) and (
            state_question or (short_question and POWER_RE.search(normalized))
        ):
            if len(rooms := grammar.matches(normalized)) == 1:
                trace["route"] = "fast-query"
                if cloud_only:
                    return await _semantic_plan(o, text, source, trace, Plan(steps=[Step(kind="query", room=rooms[0])]))
                return o._handle_query(UserIntent(intent_type="query", room=rooms[0]), text, [], source)
            return clarify("Which room should I read?")
        scene_text = re.sub(r"^(?:please )?(?:run|activate|start|kich hoat|chay)\s+", "", normalized)
        scene_text = re.sub(r"\b(?:now|please|nhe)$", "", scene_text).strip()
        scene = next((item for item in o.scenes if scene_text in {
            fold(item["name"]), fold(item["id"]), *(fold(t.strip()) for t in item["triggers"].split(","))
        } or scene_text in {"i am going to bed", "i'm going to bed"} and item["id"] == "sleep_mode"), None)
        confirmed = o.memory.buffer.last_control_turn()
        if PRIOR_OFF.fullmatch(normalized) and confirmed:
            room = o.bridge.get_room(confirmed.room) if confirmed.room else None
            current = room.devices.get(confirmed.device) if room and room.online else None
            if isinstance(current, dict):
                current = current.get("on")
            if current is not True or (utc_now() - confirmed.timestamp).total_seconds() > 120:
                confirmed = None
        context_plan = None if scene else contextual_plan(normalized, confirmed, o.registry)
        if PRIOR_OFF.fullmatch(normalized) and not context_plan:
            return clarify(suggestion(normalized))
        if not scene and not context_plan and (advice := suggestion(normalized)):
            # A bare observation never authorizes a change. Parse explicit requests
            # separately before deciding whether to show this advice.
            parsed = grammar.parse(normalized, prior)
            if not (parsed.plan or parsed.intent):
                return clarify(advice)
        else:
            parsed = grammar.parse(normalized, prior) if not (scene or context_plan) else None
    if scene:
        if not cloud_only:
            trace["route"] = "fast-scene"
            return await o._execute_scene({**scene, "scene_id": scene["id"]}, text, source)
        try:
            expected = Plan(steps=[Step(kind="control", room=item["room"], device=item["device"],
                                       action=item["action"], **(item.get("params") or {}))
                                   for item in scene["actions"]])
        except ValueError:
            return clarify("The scene contains invalid actions.")
        return await _semantic_plan(o, text, source, trace, expected)
    if context_plan:
        if cloud_only:
            return await _semantic_plan(o, text, source, trace, context_plan)
        trace["route"] = "fast-context"
        return await execute_plan(o, context_plan, text, source, "Contextual plan")
    if not cloud_only and parsed.intent:
        trace["route"] = "fast-context"
        return await o.handle_intent(parsed.intent.model_copy(update={"raw_text": text}), source=source)
    if not cloud_only and parsed.plan:
        trace["route"] = "fast-plan"
        steps = parsed.plan.steps
        if len(steps) > 1 and GROUP.search(normalized) and all(
            step.kind == "control" and step.condition is None for step in steps
        ):
            first = steps[0].as_action()
            candidates = {step.room: step.device for step in steps}
            # Preserve the structured group endpoint response for a single alias.
            for match in grammar.device_re.finditer(normalized):
                alias = match.group()
                if grammar.devices[alias] == candidates and all(
                    o.resolve_device_id(room, alias) == device for room, device in candidates.items()
                ) and all(
                    step.action == first.action and step.as_action().params == first.params for step in steps
                ):
                    with span("validation"):
                        try:
                            for step in steps:
                                o.bridge.commands.registry.validate(step.as_action())
                        except CommandError as exc:
                            return CommandResponse(success=False, message=str(exc))
                    return await o._handle_group_action(alias, first.action, first.params, text, [], source)
        return await execute_plan(o, parsed.plan, text, source, "Deterministic plan")
    if o.planner and (not parsed.unresolved or cloud_only):
        with span("retrieval"):
            expected = parsed.plan or ground_for_model(grammar, normalized, prior)
        if expected:
            return await _semantic_plan(o, text, source, trace, expected)
    trace["route"] = "offline-clarification"
    return o._record_and_return(source, text, "Offline clarification", clarify())


async def semantic_plan(o, text, source):
    """Run the same request guards with the model selected as the planner."""
    return await route_text(o, text, source, cloud_only=True)


async def _semantic_plan(o, source_text, source, trace, expected):
    if not o.planner:
        return clarify("A model provider is unavailable.")
    # The ordered list is the authorization boundary. It includes repeated
    # targets and query selectors, so a set comparison cannot weaken the request.
    context = {"grounded_steps": [step.model_dump(exclude_none=True) for step in expected.steps]}
    trace["route"] = "semantic"
    trace["llm_calls"] += 1
    with span("llm"):
        plan = await o.planner.plan(source_text, context)
    if not plan or plan.clarification:
        return clarify("The model could not produce a validated plan.")
    with span("validation"):
        candidate = [step.model_copy(update={"color": step.color.upper()}) if step.color else step
                     for step in plan.steps]
        if candidate != expected.steps:
            return clarify("The proposed plan changed, omitted or added a requested step.")
    return await execute_plan(o, expected, source_text, source, "Semantic plan")


def sensor_answer(o, room, sensor, aggregate=None):
    rooms = o.bridge.get_rooms()
    expected = [rid for rid, spec in o.registry["rooms"].items()
                if (room == "all" or rid == room) and sensor in spec.get("sensors", [])]
    observed_at = utc_now()
    readings = {}
    timestamps = {}
    unavailable = []
    for rid in expected:
        state = rooms.get(rid)
        if state is None:
            unavailable.append(rid)
            continue
        value = getattr(state.sensors, sensor, None)
        if not state.online or not state.updated_at or value is None or (
            observed_at - state.updated_at
        ).total_seconds() > o.bridge.fresh_seconds:
            unavailable.append(rid)
        else:
            readings[rid] = value
            timestamps[rid] = state.updated_at.isoformat()
    complete = bool(expected) and not unavailable
    if aggregate == "max" and complete:
        highest = max(readings.values())
        readings = {rid: value for rid, value in readings.items() if value == highest}
    return CommandResponse(
        success=complete, room=room, status="read" if complete else "telemetry_unavailable",
        message=f"{sensor}: {readings}" if complete else "A required sensor reading is missing, stale or offline.",
        state={"sensor": sensor, "readings": readings if complete else {}, "sampled_at": timestamps,
               "freshness": "fresh" if complete else "unavailable", "missing_rooms": unavailable,
               **({"aggregate": aggregate} if aggregate else {})},
    )


async def execute_plan(o, plan, text, source, label):
    validated = []
    with span("validation"):
        try:
            for step in plan.steps:
                if step.kind == "query" and any((step.device, step.action, step.color, step.brightness is not None)):
                    raise CommandError("Query includes actuator fields")
                if step.kind == "control" and (step.sensor is not None or step.aggregate is not None):
                    raise CommandError("Actuation includes query fields")
                if step.aggregate and (step.room != "all" or step.sensor != "temperature"):
                    raise CommandError("Unsupported aggregate query")
                if step.room != "all" and step.room not in o.registry["rooms"]:
                    raise CommandError("Unknown room")
                if step.kind == "query" and step.sensor and step.room != "all" and (
                    step.sensor not in o.registry["rooms"][step.room].get("sensors", [])
                ):
                    raise CommandError("Sensor is unavailable in the selected room")
                if step.condition:
                    c = step.condition
                    sensor_config = o.registry["rooms"].get(c.room, {}).get("sensors", ())
                    lo, hi = ATOMIC_LIMITS[c.sensor]
                    if c.sensor not in sensor_config or not lo <= c.value <= hi:
                        raise CommandError("Condition sensor or threshold is out of range")
                action = None if step.kind == "query" else o.bridge.commands.registry.validate(step.as_action())
                validated.append((step, action))
        except (ValueError, CommandError) as exc:
            return CommandResponse(success=False, message=str(exc))

    results = []
    for step, action in validated:
        if results and not results[-1].success:
            results.append(CommandResponse(success=False, room=step.room, device=step.device,
                                           message="An earlier operation failed.", status="not_executed"))
            continue
        if c := step.condition:
            condition = sensor_answer(o, c.room, c.sensor)
            if not condition.success:
                results.append(condition.model_copy(update={"state": None, "room": step.room, "device": step.device}))
                continue
            value = condition.state["readings"][c.room]
            if not (value > c.value if c.op == "gt" else value < c.value):
                results.append(CommandResponse(success=True, room=step.room, device=step.device,
                                               message="Condition false. Output unchanged.", status="skipped"))
                continue
        if action:
            results.append(await o._execute_single(action.room, action.device, action.action,
                                                   action.params, text, "control", [], source))
        elif step.sensor:
            results.append(sensor_answer(o, step.room, step.sensor, step.aggregate))
        else:
            results.append(o._handle_query(UserIntent(intent_type="query", room=step.room), text, [], source))
    if len(results) == 1 and results[0].status != "skipped":
        return results[0]
    if sum(reply.status == "acknowledged" for reply in results) > 1:
        o.record_multiple_controls(text)
    successful = sum(reply.success for reply in results)
    return o._record_and_return(source, text, label, CommandResponse(
        success=bool(results) and successful == len(results),
        message=f"{label}: {successful}/{len(results)} steps succeeded.",
        state=[reply.model_dump(mode="json") for reply in results],
    ))
