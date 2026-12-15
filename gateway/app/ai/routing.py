"""Route requests and execute only plans validated against the current registry."""

import re
from time import perf_counter

from app.ai.language import COMFORT, DENIED, GROUP, POWER, POWER_RE, PRONOUN, QUERY_RE, SPLIT, fold, pattern
from app.ai.timing import request_trace, span
from app.schemas import CommandResponse, UserIntent, utc_now
from app.services.commands import CommandError

ATOMIC_LIMITS = {"temperature": (-40, 85), "humidity": (0, 100), "light": (0, 4095)}
CONDITIONAL = pattern(("if", "neu", "when", "khi", "provided", "whenever", "unless", "tru khi"))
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
        if state_question or (short_question and POWER_RE.search(normalized)):
            if len(rooms := grammar.matches(normalized)) == 1:
                return o._handle_query(UserIntent(intent_type="query", room=rooms[0]), text, [], source)
            return clarify("Which room should I read?")
        scene_text = re.sub(r"^(?:please )?(?:run|activate|start|kich hoat|chay)\s+", "", normalized)
        scene_text = re.sub(r"\b(?:now|please|nhe)$", "", scene_text).strip()
        scene = next((item for item in o.scenes if scene_text in {
            fold(item["name"]), fold(item["id"]), *(fold(t.strip()) for t in item["triggers"].split(","))
        } or scene_text in {"i am going to bed", "i'm going to bed"} and item["id"] == "sleep_mode"), None)
        if scene and not cloud_only:
            parsed = None
        elif not cloud_only and COMFORT.search(normalized) and not POWER_RE.search(normalized) and (
            not grammar.device_re.search(normalized) and not CONDITIONAL.search(normalized)
        ):
            parsed = None
        else:
            parsed = grammar.parse(normalized, prior)
    if scene and not cloud_only:
        trace["route"] = "fast-scene"
        return await o._execute_scene({**scene, "scene_id": scene["id"]}, text, source)
    if parsed is None:
        trace["route"] = "fast-context"
        return await o.handle_intent(o.parse_text_to_intent(text), source=source)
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
        return await _semantic_plan(o, normalized, text, source, trace, prior)
    trace["route"] = "offline-clarification"
    return o._record_and_return(source, text, "Offline clarification", clarify())


async def semantic_plan(o, text, source):
    """Run the same request guards with the model selected as the planner."""
    return await route_text(o, text, source, cloud_only=True)


async def _semantic_plan(o, normalized, source_text, source, trace, prior):
    with span("retrieval"):
        grammar = o.language
        rooms = set(grammar.matches(normalized))
        scopes = {}
        read_rooms = set()
        global_scope = rooms if len(rooms) == 1 else set()
        clauses = SPLIT.split(normalized)
        previous_actions = set()
        for part in clauses:
            clause_rooms = set(grammar.matches(part)) or global_scope
            without_rooms = grammar.room_re.sub(" ", part)
            actions = {POWER[m.group()] for m in POWER_RE.finditer(without_rooms)}
            aliases = {m.group() for m in grammar.device_re.finditer(without_rooms)}
            if QUERY_RE.search(part) and not part.startswith(("if ", "neu ")):
                read_rooms.update(clause_rooms or (set(o.registry["rooms"]) if GROUP.search(part) else ()))
            if not aliases and PRONOUN.search(without_rooms) and prior and prior.room in o.registry["rooms"] and (
                not clause_rooms or prior.room in clause_rooms
            ):
                aliases = {prior.device}
                clause_rooms = {prior.room}
            if not aliases:
                if actions and not QUERY_RE.search(part):
                    return clarify("Identify the device in each control step.")
                continue
            if not actions and QUERY_RE.search(part):
                continue
            actions = actions or previous_actions
            if not actions:
                continue
            if grammar.colors_re.search(part) or "#" in part:
                actions.add("color")
            for alias in aliases:
                choices = {(room, device) for room, device in grammar.devices.get(alias, {}).items()
                           if not clause_rooms or room in clause_rooms}
                if not choices or (not GROUP.search(part) and not clause_rooms and len(choices) > 1):
                    return clarify("Which room should I use?")
                for pair in choices:
                    scopes.setdefault(pair, set()).update(actions)
            previous_actions = actions
        targets = set(scopes)
        read_requested = bool(read_rooms)
        if not targets and not read_requested:
            trace["route"] = "offline-clarification"
            return clarify()
        allowed = read_rooms | rooms | {room for room, _ in targets}
        context = {
            room: {
                "devices": {dev: spec["actions"] for dev, spec in cfg["devices"].items() if (room, dev) in targets},
                "sensors": cfg.get("sensors", []) if read_requested or CONDITIONAL.search(normalized) else [],
            }
            for room, cfg in o.registry["rooms"].items() if room in allowed
        }

    trace["route"] = "semantic"
    trace["llm_calls"] += 1
    with span("llm"):
        plan = await o.planner.plan(source_text, context)
    if not plan or not plan.steps or plan.clarification:
        return clarify("The model could not produce a validated plan.")

    with span("validation"):
        controlled = set()
        for step in plan.steps:
            if step.room not in context and not (step.kind == "query" and step.room == "all" and not rooms):
                return clarify("The model selected a room outside this request.")
            if step.kind == "query" and not (step.room in read_rooms or step.room == "all" and read_rooms == set(o.registry["rooms"])):
                return clarify("The query was not grounded in the request.")
            if step.kind == "control":
                pair = step.room, step.device
                if step.action not in scopes.get(pair, set()):
                    return clarify("The proposed target or operation was not grounded in the request.")
                if step.action == "color":
                    requested_colors = {grammar.colors[match.group()] for match in grammar.colors_re.finditer(normalized)
                                        if match.group() in grammar.colors}
                    requested_colors.update(value.upper() for value in re.findall(r"#[0-9a-f]{6}(?!\w)", normalized))
                    requested_levels = set(int(value) for value in re.findall(r"([+-]?\d+)\s*(?:%|percent\b|phan tram\b)", normalized))
                    if (step.color or "").upper() not in requested_colors or (
                        step.brightness not in requested_levels if requested_levels else step.brightness is not None
                    ):
                        return clarify("The proposed color or brightness was not grounded in the request.")
                if pair in controlled:
                    return clarify("Multiple operations on one device need explicit order.")
                controlled.add(pair)
            if step.kind == "control" and CONDITIONAL.search(normalized):
                marker = CONDITIONAL.search(normalized)
                expression = normalized[marker.end():]
                expression = re.split(r"\s+(?:then|thi)\s+|,\s+(?=(?:turn|switch|bat|tat|mo|set)\b)", expression, maxsplit=1)[0]
                condition = grammar.condition(expression)
                if condition is None or step.condition != condition:
                    return clarify("Specify the condition with a room, sensor and numeric threshold.")
            elif step.condition:
                return clarify("The proposed condition was not grounded in the request.")
        if controlled and controlled != targets:
            return clarify("The proposed plan omitted at least one requested device.")
    return await execute_plan(o, plan, source_text, source, "Semantic plan")


async def execute_plan(o, plan, text, source, label):
    validated = []
    with span("validation"):
        try:
            for step in plan.steps:
                if step.kind == "query" and any((step.device, step.action, step.color, step.brightness is not None)):
                    raise CommandError("Query includes actuator fields")
                if step.kind == "control" and step.sensor is not None:
                    raise CommandError("Actuation includes query fields")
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
        if c := step.condition:
            state = o.bridge.get_room(c.room)
            value = getattr(state.sensors, c.sensor) if state else None
            if not state or not state.online or not state.updated_at or value is None or (
                utc_now() - state.updated_at
            ).total_seconds() > o.bridge.fresh_seconds:
                results.append(CommandResponse(success=False, message="Condition telemetry is stale or unavailable."))
                continue
            if not (value > c.value if c.op == "gt" else value < c.value):
                results.append(CommandResponse(success=True, message="Condition false. Output unchanged.", status="skipped"))
                continue
        if action:
            results.append(await o._execute_single(action.room, action.device, action.action,
                                                   action.params, text, "control", [], source))
        elif step.sensor:
            rooms = o.bridge.get_rooms()
            chosen = rooms if step.room == "all" else {step.room: rooms[step.room]}
            values = {room: getattr(state.sensors, step.sensor) for room, state in chosen.items()
                      if state.online and state.updated_at and (
                          utc_now() - state.updated_at
                      ).total_seconds() <= o.bridge.fresh_seconds and getattr(state.sensors, step.sensor) is not None}
            results.append(CommandResponse(success=bool(values), room=step.room,
                                           message=f"{step.sensor}: {values}" if values else "No fresh sensor reading.",
                                           state={"sensor": step.sensor, "readings": values}))
        else:
            results.append(o._handle_query(UserIntent(intent_type="query", room=step.room), text, [], source))
    if len(results) == 1 and results[0].status != "skipped":
        return results[0]
    successful = sum(reply.success for reply in results)
    return o._record_and_return(source, text, label, CommandResponse(
        success=bool(results) and successful == len(results),
        message=f"{label}: {successful}/{len(results)} steps succeeded.",
        state=[reply.model_dump(mode="json") for reply in results],
    ))
