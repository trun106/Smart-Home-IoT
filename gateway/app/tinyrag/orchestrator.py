"""TinyRAG orchestrator: memory-grounded intent resolution & deterministic actuation."""

from __future__ import annotations

import asyncio
import re
import uuid
from collections import OrderedDict, deque
from pathlib import Path
from typing import Any

from app.api_policy import conversation
from app.ai.language import Language
from app.ai.routing import route_text
from app.ai.timing import span
from app.iot.serial_bridge import SerialBridge
from app.services.commands import CommandError
from app.schemas import utc_now
from app.schemas import (
    CommandResponse,
    DeviceAction,
    RoomState,
    TinyRagLogEntry,
    TinyRagStatusResponse,
    UserIntent,
)
from app.tinyrag.faiss_memory import TinyRagMemory, TurnRecord

PRONOUN_TOKENS = {"it", "that", "this", "nó", "no", "đó", "do", "cái đó", "cai do"}
ALL_ROOMS_PATTERNS = (
    "all rooms",
    "every room",
    "all fans",
    "all lights",
    "tất cả",
    "tat ca",
    "mọi phòng",
    "moi phong",
    "bật hết",
    "bat het",
    "tắt hết",
    "tat het",
    "hết quạt",
    "het quat",
    "hết đèn",
    "het den",
)
QUERY_PATTERNS = (
    "nhiệt độ",
    "nhiet do",
    "bao nhiêu độ",
    "bao nhieu do",
    "độ ẩm",
    "do am",
    "trạng thái",
    "trang thai",
    "kiểm tra",
    "kiem tra",
    "temperature",
    "humidity",
    "status",
    "how hot",
    "what is the temp",
    "check",
)
COMFORT_PATTERNS = (
    "nóng quá",
    "nong qua",
    "hơi nóng",
    "hoi nong",
    "oi bức",
    "oi buc",
    "làm mát",
    "lam mat",
    "i'm hot",
    "i am hot",
    "so hot",
    "too hot",
    "feeling hot",
)


class TinyRagOrchestrator:
    """Coordinates KB FAISS, Session FAISS, Buffer Window, PIR, and DHT20 reasoning."""

    def __init__(
        self,
        registry: dict[str, Any],
        bridge: SerialBridge,
        index_dir: Path,
        max_logs: int = 30,
    ) -> None:
        self.registry = registry
        self.bridge = bridge
        self.index_dir = index_dir
        self.memory = TinyRagMemory(registry=registry, index_dir=index_dir)
        self.logs = OrderedDict()
        self.max_logs = max_logs
        self.planner = None
        self.language = Language(registry)
        self.scenes = self.memory.kb_faiss.list_scenes()

    @property
    def recent_logs(self):
        key = conversation.get()
        logs = self.logs.setdefault(key, deque(maxlen=self.max_logs))
        self.logs.move_to_end(key)
        while len(self.logs) > 128:
            self.logs.popitem(last=False)
        return logs

    def rebuild_kb(self, registry: dict[str, Any]) -> int:
        """Rebuild the persistent Knowledge Base FAISS index after node provisioning."""
        self.registry = registry
        self.language = Language(registry)
        result = self.memory.kb_faiss.build_from_registry(registry)
        self.scenes = self.memory.kb_faiss.list_scenes()
        return result

    def resolve_room_id(self, raw_room: str | None) -> str | None:
        """Resolve a room ID or English/Vietnamese alias to its canonical room key."""
        if not raw_room:
            return None
        needle = raw_room.strip().lower()
        if needle in {"all", "all_rooms", "tất cả"}:
            return "all"

        rooms = self.bridge.get_rooms()
        if needle in rooms:
            return needle

        for room_id, cfg in self.registry.get("rooms", {}).items():
            if needle == room_id.lower() or needle == str(cfg.get("name", "")).lower():
                return room_id
            for alias in cfg.get("aliases", []):
                if needle == str(alias).strip().lower():
                    return room_id

        for room_id, state in rooms.items():
            if needle == state.name.lower():
                return room_id
        return None

    def resolve_device_id(self, room_id: str, raw_device: str | None) -> str | None:
        """Resolve a device name or alias within a specific room."""
        if not raw_device:
            return None
        needle = raw_device.strip().lower()
        room_state = self.bridge.get_room(room_id)
        if room_state and needle in room_state.devices:
            return needle

        room_cfg = self.registry.get("rooms", {}).get(room_id, {})
        for dev_id, dev_cfg in room_cfg.get("devices", {}).items():
            if needle == dev_id.lower():
                return dev_id
            for alias in dev_cfg.get("aliases", []):
                if needle == str(alias).strip().lower():
                    return dev_id
        return None

    def resolve_color(self, raw_color: str | None) -> str | None:
        """Convert a color name (English/Vietnamese) or hex string to #RRGGBB."""
        if not raw_color:
            return None
        cleaned = raw_color.strip()
        if cleaned.startswith("#") and len(cleaned) in (4, 7):
            return cleaned.upper()
        presets = self.registry.get("color_presets", {})
        return presets.get(cleaned.lower(), cleaned)

    def get_rpc_method(self, room_id: str, device_id: str) -> str | None:
        """Look up the CoreIoT/Serial RPC method for a room's device."""
        return (
            self.registry.get("rooms", {})
            .get(room_id, {})
            .get("devices", {})
            .get(device_id, {})
            .get("rpc_method")
        )

    def parse_text_to_intent(self, text: str) -> UserIntent:
        """Parse free-form English/Vietnamese text into a structured UserIntent."""
        lowered = text.lower().strip()

        # 1. Detect comfort / cooling expressions
        if any(pat in lowered for pat in COMFORT_PATTERNS):
            room_found = self._extract_room_from_text(lowered)
            return UserIntent(
                intent_type="comfort",
                device="fan",
                action="on",
                room=room_found,
                raw_text=text,
            )

        # 2. Detect status/sensor queries
        if any(pat in lowered for pat in QUERY_PATTERNS):
            room_found = self._extract_room_from_text(lowered)
            return UserIntent(
                intent_type="query",
                room=room_found,
                raw_text=text,
            )

        # 3. Extract room (including group 'all')
        room_found = "all" if any(pat in lowered for pat in ALL_ROOMS_PATTERNS) else self._extract_room_from_text(lowered)

        # 4. Extract color & brightness
        params: dict[str, Any] = {}
        color_found = self._extract_color_from_text(lowered)
        if color_found:
            params["color"] = color_found

        brightness_match = re.search(r"(-?\d+)\s*%", lowered)
        if brightness_match:
            params["brightness"] = int(brightness_match.group(1))

        # 5. Extract action
        if any(tok in lowered for tok in ("tắt", "tat ", "turn off", "switch off", "off ")):
            action = "off"
        elif lowered.endswith(" off"):
            action = "off"
        elif color_found and not any(tok in lowered for tok in ("bật", "turn on")):
            action = "color"
        elif color_found:
            action = "color"
        elif re.search(r"\b(?:bật|bat|mở|mo|turn on|switch on|on)\b", lowered):
            action = "on"
        else:
            action = None

        # 6. Extract device or pronoun
        device_found = self._extract_device_from_text(lowered)
        if not device_found and any(re.search(rf"\b{re.escape(p)}\b", lowered) for p in ("it", "that", "nó", "đó")):
            device_found = "it"
        if not device_found and color_found:
            device_found = "rgb_led"

        return UserIntent(
            intent_type="control",
            device=device_found,
            action=action,
            room=room_found,
            parameters=params,
            raw_text=text,
        )

    def _extract_room_from_text(self, lowered: str) -> str | None:
        for room_id, cfg in self.registry.get("rooms", {}).items():
            candidates = [room_id.lower(), str(cfg.get("name", "")).lower()] + [
                str(a).lower() for a in cfg.get("aliases", [])
            ]
            for alias in sorted(candidates, key=len, reverse=True):
                if alias and re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", lowered):
                    return room_id
        for room_id, state in self.bridge.get_rooms().items():
            if room_id.lower() in lowered or state.name.lower() in lowered:
                return room_id
        return None

    def _extract_device_from_text(self, lowered: str) -> str | None:
        alias_pairs: list[tuple[str, str]] = []
        for room_cfg in self.registry.get("rooms", {}).values():
            for dev_id, dev_cfg in room_cfg.get("devices", {}).items():
                alias_pairs.append((dev_id.lower(), dev_id))
                for alias in dev_cfg.get("aliases", []):
                    alias_pairs.append((str(alias).lower(), dev_id))
        for alias, dev_id in sorted(alias_pairs, key=lambda x: len(x[0]), reverse=True):
            if alias and alias in lowered:
                return dev_id
        return None

    def _extract_color_from_text(self, lowered: str) -> str | None:
        hex_match = re.search(r"#[0-9a-f]{6}\b", lowered)
        if hex_match:
            return hex_match.group(0).upper()
        presets = self.registry.get("color_presets", {})
        for name in sorted(presets.keys(), key=len, reverse=True):
            if re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)", lowered):
                return presets[name]
        return None

    async def handle_text(self, text: str, source: str = "chat") -> CommandResponse:
        return await route_text(self, text, source)

    async def _execute_scene(
        self, scene: dict[str, Any], query_str: str, source: str
    ) -> CommandResponse:
        """Execute all device actions belonging to a FAISS-matched scene."""
        scene_name = scene.get("name", scene.get("scene_id", "Scene"))
        score = scene.get("score", 1.0)
        reasoning = [
            f"KB FAISS Scene Match (score={score}): '{scene_name}' -> {len(scene.get('actions', []))} actions."
        ]
        actions = []
        try:
            for item in scene.get("actions", []):
                rid = self.resolve_room_id(item.get("room"))
                did = self.resolve_device_id(rid, item.get("device")) if rid and rid != "all" else None
                if not did:
                    raise CommandError("Scene contains an unknown room or device")
                params = dict(item.get("params") or {})
                if "color" in params and params["color"] is not None:
                    params["color"] = self.resolve_color(str(params["color"]))
                action = DeviceAction(room=rid, device=did, action=item.get("action"), params=params)
                actions.append(self.bridge.commands.registry.validate(action))
        except (CommandError, TypeError, ValueError):
            return CommandResponse(success=False, status="invalid_scene",
                                   message=f"{scene_name} contains an unsupported action.")

        results = []
        for act in actions:
            try:
                ident, new_state = await self.bridge.commands.execute(act)
                results.append({"room": act.room, "device": act.device, "state": new_state,
                                "command_id": ident, "status": "acknowledged"})
            except CommandError as exc:
                results.append({"room": act.room, "device": act.device, "error": str(exc),
                                "status": exc.status, "command_id": exc.command_id})

        updated = sum("state" in result for result in results)
        if updated:
            self.record_multiple_controls(query_str)
        success = bool(results) and updated == len(scene.get("actions", []))
        if success:
            self.memory.session_faiss.add_turn(query_str, {"room": "all", "device": scene.get("scene_id"), "action": "scene"})
        return self._record_and_return(
            source=source,
            query=query_str,
            route="Choice B: FAISS Scene",
            response=CommandResponse(
                success=success,
                message=f"{scene_name}: {updated}/{len(scene.get('actions', []))} devices updated.",
                room="all",
                device=scene.get("scene_id"),
                state=results,
                reasoning=reasoning,
            ),
        )

    def add_custom_scene(self, scene: dict[str, Any]) -> int:
        """Save a custom scene and rebuild the persistent KB FAISS index."""
        result = self.memory.kb_faiss.add_custom_scene(scene, self.registry)
        self.scenes = self.memory.kb_faiss.list_scenes()
        return result

    async def handle_intent(self, intent: UserIntent, source: str = "smart-command") -> CommandResponse:
        """Execute the staged TinyRAG pipeline (Memory -> Disambiguate -> Actuate)."""
        reasoning: list[str] = []
        query_str = intent.raw_text or f"{intent.intent_type} {intent.action or ''} {intent.device or ''} {intent.room or ''}".strip()

        # Stage 1: Memory retrieval (KB FAISS + Session FAISS)
        with span("retrieval"):
            kb_hits = self.memory.kb_faiss.search(query_str, top_k=2)
            session_hits = self.memory.session_faiss.search(query_str, top_k=1)
        if kb_hits:
            top = kb_hits[0]
            reasoning.append(f"KB FAISS (score={top['score']}): {top['text']}")

        if session_hits and session_hits[0]["score"] >= 0.45:
            s_top = session_hits[0]
            reasoning.append(
                f"Session FAISS (score={s_top['score']}): prior turn '{s_top['text']}' -> {s_top.get('room')}.{s_top.get('device')}"
            )

        # Stage 2: Choice C — Status Query
        if intent.intent_type == "query":
            return self._handle_query(intent, query_str, reasoning, source)

        # Stage 3: Pronoun / missing device resolution via Buffer Window Memory
        target_device_raw = intent.device or ("fan" if intent.intent_type == "comfort" else None)
        target_action = intent.action or ("on" if intent.intent_type == "comfort" else None)
        if target_action not in {"on", "off", "color"}:
            return CommandResponse(success=False, needs_clarification=True, message="Specify a supported action.")
        resolved_room_raw = intent.room

        if not target_device_raw:
            return self._record_and_return(source, query_str, "Choice A: Clarification",
                CommandResponse(success=False, needs_clarification=True, message="Specify the device to control."))
        if target_device_raw.strip().lower() in PRONOUN_TOKENS:
            last_turn = self.memory.buffer.last_actionable_turn()
            if last_turn and last_turn.device:
                target_device_raw = last_turn.device
                if not resolved_room_raw:
                    resolved_room_raw = last_turn.room
                reasoning.append(
                    f"Buffer Window Memory: resolved pronoun/follow-up -> {resolved_room_raw}.{target_device_raw}"
                )
            else:
                reasoning.append("Buffer Window Memory: no prior actionable device found.")
                return self._record_and_return(
                    source=source,
                    query=query_str,
                    route="Choice A: Clarification",
                    response=CommandResponse(
                        success=False,
                        needs_clarification=True,
                        message="Please specify which device and room you want to control (e.g., fan, led, rgb_led).",
                        reasoning=reasoning,
                    ),
                )

        # Stage 4: Group / Multi-Room Actuation ('all')
        if resolved_room_raw and self.resolve_room_id(resolved_room_raw) == "all":
            return await self._handle_group_action(
                target_device_raw=target_device_raw,
                target_action=target_action,
                params=intent.parameters,
                query_str=query_str,
                reasoning=reasoning,
                source=source,
            )

        # Stage 5: Explicit room or Choice A/B disambiguation
        if resolved_room_raw:
            room_id = self.resolve_room_id(resolved_room_raw)
            if not room_id:
                return self._record_and_return(
                    source=source,
                    query=query_str,
                    route="Choice A: Clarification",
                    response=CommandResponse(
                        success=False,
                        needs_clarification=True,
                        message=f"Unknown room '{resolved_room_raw}'. Available rooms: {', '.join(self.bridge.get_rooms().keys())}.",
                        reasoning=reasoning,
                    ),
                )
            reasoning.append(f"Target room resolved: {room_id}.")
            return await self._execute_single(
                room_id=room_id,
                device_raw=target_device_raw,
                action=target_action,
                params=intent.parameters,
                query_str=query_str,
                intent_type=intent.intent_type,
                reasoning=reasoning,
                source=source,
            )

        # No explicit room: find candidate rooms with matching device
        rooms = self.bridge.get_rooms()
        candidates: list[tuple[str, str, RoomState]] = []
        for rid, st in rooms.items():
            did = self.resolve_device_id(rid, target_device_raw)
            if did:
                candidates.append((rid, did, st))

        if not candidates:
            return self._record_and_return(
                source=source,
                query=query_str,
                route="Choice A: Clarification",
                response=CommandResponse(
                    success=False,
                    needs_clarification=True,
                    message=f"No room has a device matching '{target_device_raw}'.",
                    reasoning=reasoning,
                ),
            )

        if len(candidates) == 1:
            rid, did, _ = candidates[0]
            reasoning.append(f"Only {rid} has '{did}'.")
            return await self._execute_single(
                room_id=rid,
                device_raw=did,
                action=target_action,
                params=intent.parameters,
                query_str=query_str,
                intent_type=intent.intent_type,
                reasoning=reasoning,
                source=source,
            )

        # PIR occupancy check
        occupied = [(rid, did, st) for rid, did, st in candidates if st.online and st.updated_at and (utc_now() - st.updated_at).total_seconds() <= self.bridge.fresh_seconds and st.sensors.motion is True]
        reasoning.append(f"PIR occupancy check: {[r for r, _, _ in occupied] or 'none occupied'}.")

        if intent.intent_type == "comfort" and len(occupied) == 1:
            rid, did, st = occupied[0]
            if st.sensors.temperature is not None:
                reasoning.append(f"Selected {rid} (occupied via PIR, DHT20={st.sensors.temperature}°C).")
            else:
                reasoning.append(f"Selected {rid} (only occupied room via PIR).")
            return await self._execute_single(
                room_id=rid,
                device_raw=did,
                action=target_action,
                params=intent.parameters,
                query_str=query_str,
                intent_type=intent.intent_type,
                reasoning=reasoning,
                source=source,
            )

        # Comfort / fan -> compare DHT20 temperatures
        is_cooling = intent.intent_type == "comfort"
        if is_cooling:
            pool = occupied if occupied else candidates
            with_temp = [(rid, did, st) for rid, did, st in pool if st.online and st.updated_at and (utc_now() - st.updated_at).total_seconds() <= self.bridge.fresh_seconds and st.sensors.temperature is not None]
            if with_temp:
                h_rid, h_did, h_st = max(
                    with_temp, key=lambda item: float(item[2].sensors.temperature or 0.0)
                )
                temp_val = float(h_st.sensors.temperature or 0.0)
                reasoning.append(
                    f"DHT20 comparison across {[r for r, _, _ in with_temp]}: hottest is {h_rid} at {temp_val}°C."
                )
                if temp_val >= 28.0:
                    return await self._execute_single(
                        room_id=h_rid,
                        device_raw=h_did,
                        action=target_action,
                        params=intent.parameters,
                        query_str=query_str,
                        intent_type=intent.intent_type,
                        reasoning=reasoning,
                        source=source,
                    )

        # Buffer window room continuity fallback (only if not a brand-new generic light ambiguity)
        candidate_ids = {r for r, _, _ in candidates}
        recent_room = self.memory.buffer.last_mentioned_room()
        if intent.intent_type == "comfort" and recent_room and recent_room in candidate_ids:
            reasoning.append(f"Buffer Window Memory: inferred room '{recent_room}' from recent turn.")
            return await self._execute_single(
                room_id=recent_room,
                device_raw=target_device_raw,
                action=target_action,
                params=intent.parameters,
                query_str=query_str,
                intent_type=intent.intent_type,
                reasoning=reasoning,
                source=source,
            )

        candidate_names = [st.name for _, _, st in candidates]
        reasoning.append(f"Ambiguous target among {candidate_names}; requesting clarification.")
        return self._record_and_return(
            source=source,
            query=query_str,
            route="Choice A: Clarification",
            response=CommandResponse(
                success=False,
                needs_clarification=True,
                message=f"Which room would you like to control ({', '.join(candidate_names)})?",
                reasoning=reasoning,
            ),
        )

    def _handle_query(
        self,
        intent: UserIntent,
        query_str: str,
        reasoning: list[str],
        source: str,
    ) -> CommandResponse:
        rooms = self.bridge.get_rooms()
        target_rid = self.resolve_room_id(intent.room) if intent.room else None

        if intent.room and not target_rid:
            return CommandResponse(success=False, needs_clarification=True, message="Unknown room.")
        if target_rid and target_rid in rooms:
            st = rooms[target_rid]
            self.memory.buffer.add_turn(TurnRecord(raw_text=query_str, intent_type="query", room=target_rid))
            summary = (
                f"{st.name} ({'online' if st.online else 'offline'}): {st.sensors.temperature}°C, {st.sensors.humidity}% humidity, "
                f"motion={'detected' if st.sensors.motion else 'idle'}."
            )
            reasoning.append(f"Queried live telemetry for {target_rid}.")
            return self._record_and_return(
                source=source,
                query=query_str,
                route="Choice C: Query",
                response=CommandResponse(
                    success=True,
                    message=summary,
                    room=target_rid,
                    state=st.model_dump(mode="json"),
                    reasoning=reasoning,
                ),
            )

        parts = []
        for st in rooms.values():
            parts.append(
                f"{st.name}: {st.sensors.temperature}°C, {st.sensors.humidity}% RH, "
                f"motion={'yes' if st.sensors.motion else 'no'}"
            )
        reasoning.append(f"Queried live telemetry across {len(rooms)} rooms.")
        return self._record_and_return(
            source=source,
            query=query_str,
            route="Choice C: Query",
            response=CommandResponse(
                success=True,
                message=" | ".join(parts),
                state={rid: st.model_dump(mode="json") for rid, st in rooms.items()},
                reasoning=reasoning,
            ),
        )

    async def _handle_group_action(
        self,
        target_device_raw: str,
        target_action: str,
        params: dict[str, Any],
        query_str: str,
        reasoning: list[str],
        source: str,
    ) -> CommandResponse:
        rooms = self.bridge.get_rooms()
        matched: list[tuple[str, str]] = []
        for rid in rooms:
            did = self.resolve_device_id(rid, target_device_raw)
            if did:
                matched.append((rid, did))

        if not matched:
            return self._record_and_return(
                source=source,
                query=query_str,
                route="Choice A: Clarification",
                response=CommandResponse(
                    success=False,
                    needs_clarification=True,
                    message=f"No rooms contain device '{target_device_raw}'.",
                    reasoning=reasoning,
                ),
            )

        clean_params = dict(params)
        if "color" in clean_params and clean_params["color"] is not None:
            clean_params["color"] = self.resolve_color(str(clean_params["color"]))

        try:
            with span("validation"):
                actions = [self.bridge.commands.registry.validate(
                    DeviceAction(room=rid, device=did, action=target_action, params=clean_params)
                ) for rid, did in matched]
        except (ValueError, CommandError) as exc:
            return CommandResponse(success=False, message=str(exc))

        async def confirmed(action):
            try:
                return await self.bridge.send_command(action)
            except CommandError as exc:
                return {"error": str(exc), "status": exc.status}

        states = await asyncio.gather(*(confirmed(action) for action in actions))
        results = {action.room: state for action, state in zip(actions, states)}

        if any(isinstance(state, dict) and "error" in state for state in results.values()):
            return CommandResponse(success=False, message="Group command partially completed or failed.", room="all", state=results)
        reasoning.append(f"Group actuation executed across {[f'{r}.{d}' for r, d in matched]}.")
        self.memory.buffer.add_turn(
            TurnRecord(
                raw_text=query_str,
                intent_type="control",
                room="all",
                device=target_device_raw,
                action=target_action,
                params=clean_params,
            )
        )
        self.memory.session_faiss.add_turn(
            query_str,
            {"room": "all", "device": target_device_raw, "action": target_action},
        )
        return self._record_and_return(
            source=source,
            query=query_str,
            route="Choice B: Actuation",
            response=CommandResponse(
                success=True,
                message=f"Executed '{target_action}' on {target_device_raw} across {len(matched)} rooms.",
                room="all",
                device=target_device_raw,
                state=results,
                reasoning=reasoning,
            ),
        )

    async def _execute_single(
        self,
        room_id: str,
        device_raw: str,
        action: str,
        params: dict[str, Any],
        query_str: str,
        intent_type: str,
        reasoning: list[str],
        source: str,
    ) -> CommandResponse:
        device_id = self.resolve_device_id(room_id, device_raw)
        if not device_id:
            return self._record_and_return(
                source=source,
                query=query_str,
                route="Choice A: Clarification",
                response=CommandResponse(
                    success=False,
                    needs_clarification=True,
                    message=f"Device '{device_raw}' is not available in {room_id}.",
                    reasoning=reasoning,
                ),
            )

        room_state = self.bridge.get_room(room_id)
        current_dev_state = room_state.devices.get(device_id) if room_state else None
        note = self.memory.session_faiss.check_contradiction_or_redundancy(
            room_id, device_id, action, current_dev_state
        )
        if note:
            reasoning.append(note)

        clean_params = dict(params)
        if "color" in clean_params and clean_params["color"] is not None:
            clean_params["color"] = self.resolve_color(str(clean_params["color"]))

        normalized = DeviceAction(
            room=room_id,
            device=device_id,
            action=action,  # type: ignore[arg-type]
            params=clean_params,
            rpc_method=self.get_rpc_method(room_id, device_id),
        )
        try:
            ident, new_state = await self.bridge.commands.execute(normalized)
        except CommandError as exc:
            return self._record_and_return(source, query_str, "Command rejected",
                CommandResponse(success=False, message=str(exc), room=room_id, device=device_id,
                                command_id=exc.command_id, status=exc.status, reasoning=reasoning))
        room_name = room_state.name if room_state else room_id

        self.memory.buffer.add_turn(
            TurnRecord(
                raw_text=query_str,
                intent_type=intent_type,
                room=room_id,
                device=device_id,
                action=action,
                params=clean_params,
            )
        )
        self.memory.session_faiss.add_turn(
            query_str,
            {"room": room_id, "device": device_id, "action": action, "params": clean_params},
        )

        return self._record_and_return(
            source=source,
            query=query_str,
            route="Choice B: Actuation",
            response=CommandResponse(
                success=True,
                needs_clarification=False,
                message=f"Executed '{action}' on {device_id} in {room_name}.",
                room=room_id,
                device=device_id,
                state=new_state, command_id=ident, status="acknowledged",
                confirmation="simulated" if self.bridge.mock_mode else "firmware_output",
                reasoning=reasoning,
            ),
        )

    def record_manual_action(self, action: DeviceAction, response: CommandResponse) -> None:
        """Record an explicit /api/control action in memory & activity logs."""
        query_str = f"manual {action.action} {action.room}.{action.device}"
        self.memory.buffer.add_turn(
            TurnRecord(
                raw_text=query_str,
                intent_type="control",
                room=response.room,
                device=response.device,
                action=action.action,
                params=action.params,
            )
        )
        self.memory.session_faiss.add_turn(
            query_str,
            {"room": response.room, "device": response.device, "action": action.action},
        )
        self._record_and_return(
            source="manual",
            query=query_str,
            route="Choice B: Actuation",
            response=response,
        )

    def record_multiple_controls(self, text: str) -> None:
        self.memory.buffer.add_turn(TurnRecord(raw_text=text, intent_type="control", room="all"))

    def _record_and_return(
        self,
        source: str,
        query: str,
        route: str,
        response: CommandResponse,
    ) -> CommandResponse:
        entry = TinyRagLogEntry(
            id=uuid.uuid4().hex[:8],
            source=source,
            query=query,
            route=route,
            success=response.success,
            message=response.message,
            room=response.room,
            device=response.device,
            state=response.state,
            reasoning=response.reasoning,
        )
        self.recent_logs.appendleft(entry)
        return response

    def get_status(self) -> TinyRagStatusResponse:
        """Return memory vector counts and recent reasoning trace logs."""
        return TinyRagStatusResponse(
            kb_documents=len(self.memory.kb_faiss),
            session_turns=len(self.memory.session_faiss),
            buffer_turns=len(self.memory.buffer),
            logs=list(self.recent_logs),
        )
