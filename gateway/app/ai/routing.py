"""Conservative bilingual fast path and optional bounded model planning."""

import re
from functools import lru_cache
from time import perf_counter

from app.schemas import CommandResponse, DeviceAction, UserIntent, utc_now
from app.services.commands import CommandError


@lru_cache(maxsize=16)
def vocabulary_pattern(phrases):
    alternatives = "|".join(re.escape(word) for word in phrases)
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)")


def plain(orchestrator, text, phrases, pronouns):
    wording = set(phrases) | pronouns | set(orchestrator.registry.get("color_presets", {}))
    for room, config in orchestrator.registry.get("rooms", {}).items():
        wording.update([room, config.get("name", "").lower(), *config.get("aliases", [])])
        for device, capability in config.get("devices", {}).items():
            wording.update([device, *capability.get("aliases", [])])
    wording.update(
        ("turn switch set change make on off fan fans lights in the at to for of please status show tell me "
         "what is are degrees room currently current bật bat tắt tat mở mo đổi doi chỉnh chinh màu mau độ sáng "
         "do sang trong ở o tại tai giúp giup với voi đi di cho tôi toi tao em anh là la mấy may bao nhiêu nhieu "
         "đang dang sáng sang cả nhà nha có co all every it that now motion light humidity temperature "
         "lên len phòng phong home house give hiện hien").split()
    )
    residual = re.sub(r"#[0-9a-f]{6}(?!\w)|-?\d+\s*%", " ", text)
    vocabulary = tuple(sorted(filter(None, wording), key=lambda word: (-len(word), word)))
    residual = vocabulary_pattern(vocabulary).sub(" ", residual)
    return not re.search(r"[\w#%]", residual)


def combine(results, label):
    successful = sum(reply.success for reply in results)
    return CommandResponse(
        success=bool(results) and successful == len(results),
        message=f"{label}: {successful}/{len(results)} steps succeeded.",
        state=[reply.model_dump(mode="json") for reply in results],
    )


async def route_text(orchestrator, text, source, phrases, pronouns):
    started = perf_counter()
    response = await _route(orchestrator, text, source, phrases, pronouns)
    response.reasoning.append(f"Routing and execution: {(perf_counter() - started) * 1000:.2f} ms.")
    return response


async def _route(o, text, source, phrases, pronouns):
    lowered = text.lower().strip().rstrip(".?!")
    if re.search(r"\b(?:ignore|bypass|override|shell|system prompt|pretend|sudo|never|don't|do not|not|đừng|dung|không bật|khong bat|không tắt|khong tat|không được|khong duoc|bo qua|bỏ qua)\b", lowered):
        return CommandResponse(success=False, message="Unsupported or negated request.")
    for scene in o.memory.kb_faiss.list_scenes():
        triggers = {part.strip().lower() for part in scene["triggers"].split(",")}
        if lowered in triggers | {scene["name"].lower(), scene["id"]} or (
            "going to bed" in triggers and lowered in {"i am going to bed now", "i am going to bed"}
        ):
            return await o._execute_scene({**scene, "scene_id": scene["id"]}, text, source)
    parts = re.split(r"\s+(?:and then|and|rồi|và|roi|va)\s+|;\s*", lowered)
    if len(parts) <= 8:
        intents = [o.parse_text_to_intent(part) for part in parts]
        if all(plain(o, part, phrases, pronouns) and (intent.action or intent.intent_type == "query")
               for part, intent in zip(parts, intents)):
            if len(intents) == 1:
                return await o.handle_intent(intents[0], source=source)
            if all(intent.intent_type == "query" or (intent.room not in {None, "all"} and intent.device)
                   for intent in intents):
                try:
                    for intent in intents:
                        if intent.intent_type != "query":
                            device = o.resolve_device_id(intent.room, intent.device)
                            o.bridge.commands.registry.validate(
                                DeviceAction(room=intent.room, device=device or "", action=intent.action,
                                             params=intent.parameters)
                            )
                except CommandError as exc:
                    return CommandResponse(success=False, message=str(exc))
                results = [await o.handle_intent(intent, source=source) for intent in intents]
                return combine(results, "Local compound request")
    if o.planner:
        return await semantic_plan(o, text, source)
    return o._record_and_return(
        source, text, "Offline clarification",
        CommandResponse(success=False, needs_clarification=True,
                        message="Specify an available room, device and supported action."),
    )


async def semantic_plan(o, text, source):
    rooms = o.bridge.get_rooms()
    matches = {
        room for room, cfg in o.registry.get("rooms", {}).items()
        if any(re.search(rf"(?<!\w){re.escape(alias.lower())}(?!\w)", text.lower())
               for alias in [room, *cfg.get("aliases", [])])
    }
    allowed = matches or set(rooms)
    context = {
        room: {dev: cfg["actions"] for dev, cfg in o.registry["rooms"][room]["devices"].items()}
        for room in sorted(allowed)
    }
    plan = await o.planner.plan(text, context)
    if not plan or not plan.steps or plan.clarification:
        return CommandResponse(success=False, needs_clarification=True,
                               message="Unable to resolve the request to a supported plan.",
                               reasoning=["Semantic planning returned no validated action."])
    actions = []
    try:
        for step in plan.steps:
            if step.room not in context:
                raise CommandError("Unknown room in planned step")
            if step.kind == "query" and any((step.device, step.action, step.color, step.brightness is not None)):
                raise CommandError("Query plan contains actuator fields")
            if step.condition and step.condition.room not in context:
                raise CommandError("Unknown condition room")
            action = None if step.kind == "query" else o.bridge.commands.registry.validate(step.as_action())
            actions.append((step, action))
    except (ValueError, CommandError) as exc:
        return CommandResponse(success=False, message=str(exc), reasoning=["Rejected semantic plan."])
    results = []
    for step, action in actions:
        condition = step.condition
        if condition:
            state = o.bridge.get_room(condition.room)
            value = getattr(state.sensors, condition.sensor)
            if not state.online or state.updated_at is None or value is None or (
                utc_now() - state.updated_at
            ).total_seconds() > o.bridge.fresh_seconds:
                results.append(CommandResponse(success=False, message="Condition telemetry is stale or unavailable."))
                continue
            if not (value > condition.value if condition.op == "gt" else value < condition.value):
                results.append(CommandResponse(success=True, message="Condition false. Output unchanged.", status="skipped"))
                continue
        if action is None:
            results.append(o._handle_query(UserIntent(intent_type="query", room=step.room), text, [], source))
        else:
            results.append(await o._execute_single(
                action.room, action.device, action.action, action.params, text, "control", [], source
            ))
    response = combine(results, "Semantic plan")
    response.reasoning = ["One model call; room, capability and condition checked locally."]
    return o._record_and_return(source, text, "Semantic plan", response)
