"""FastAPI entry point (REST API for local dashboard, MCP tools, TinyRAG, and QR scan)."""

from __future__ import annotations

import copy
import os
import re
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from app.ai.environment import load_monitor
from app.ai.planner import Planner
from app.ai.routing import sensor_answer
from app.api_policy import caller, protect
from app.iot.coreiot_mqtt import CoreIotGateway
from app.iot.serial_bridge import SerialBridge
from app.services.commands import CommandError
from app.storage.events import EventStore
from app.schemas import (
    ChatRequest,
    CommandResponse,
    CreateSceneRequest,
    DeviceAction,
    MockSensorUpdate,
    QrProvisionPayload,
    RoomState,
    SceneDefinition,
    TinyRagStatusResponse,
    UserIntent,
    utc_now,
)
from app.tinyrag.orchestrator import TinyRagOrchestrator

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DEVICES_YAML_PATH = BASE_DIR / "config" / "devices.yaml"
FAISS_INDEX_DIR = BASE_DIR / "data" / "faiss_index"


def load_registry(path: Path = DEVICES_YAML_PATH) -> dict[str, Any]:
    """Load the YAML device and room registry."""
    if not path.exists():
        return {"rooms": {}, "color_presets": {}}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {"rooms": {}, "color_presets": {}}


registry: dict[str, Any] = load_registry()
bridge = SerialBridge(registry=registry)
orchestrator = TinyRagOrchestrator(registry=registry, bridge=bridge, index_dir=FAISS_INDEX_DIR)


events = None
cloud = None
latest_voice_request = None


@asynccontextmanager
async def lifespan(application: FastAPI):
    global events, cloud
    if not bridge.mock_mode and not any(os.getenv(f"GATEWAY_{role}_TOKEN") for role in ("ADMIN", "OPERATOR")):
        raise RuntimeError("Set GATEWAY_ADMIN_TOKEN or GATEWAY_OPERATOR_TOKEN for hardware mode")
    tokens = [value for role in ("ADMIN", "OPERATOR", "VIEWER")
              if (value := os.getenv(f"GATEWAY_{role}_TOKEN", ""))]
    if any(len(token) < 24 for token in tokens) or len(set(tokens)) != len(tokens):
        raise RuntimeError("Gateway role tokens must be distinct and contain at least 24 characters")
    if not bridge.mock_mode and any(origin.strip() == "*" for origin in os.getenv("GATEWAY_CORS_ORIGINS", "").split(",")):
        raise RuntimeError("Hardware mode requires explicit CORS origins")
    if not bridge.mock_mode and not bridge.port:
        raise RuntimeError("Set SERIAL_PORT for hardware mode; run hardware preflight to identify the coordinator")
    event_setting = os.getenv("EVENT_DB") or "data/events.sqlite3"
    event_path = event_setting if event_setting == ":memory:" else BASE_DIR / event_setting
    events = EventStore(event_path)
    bridge._events = events
    cloud = None
    old_listeners = list(bridge.listeners)
    try:
        cloud = CoreIotGateway.configured(bridge)
        model_path = BASE_DIR / (os.getenv("ANOMALY_MODEL") or "data/anomaly_model.json")
        application.state.environment = load_monitor(
            model_path, bridge.rooms, bridge.emit, cloud.add_values if cloud else None,
            bridge.mock_mode, bridge.fresh_seconds,
        )
        bridge.listeners.append(application.state.environment)
        if cloud:
            bridge.listeners.append(cloud.telemetry)
            await cloud.start()
        orchestrator.planner = Planner.configured()
        await bridge.start()
        yield
    finally:
        if cloud:
            await cloud.stop()
        await bridge.stop()
        if orchestrator.planner:
            await orchestrator.planner.close()
            orchestrator.planner = None
        bridge.listeners = old_listeners
        bridge._events = None
        events.close()
        events = cloud = None


app = FastAPI(
    title="Smart-Home-IoT Local Gateway",
    version="0.2.1",
    description="Local FastAPI gateway bridging ESP32/Simulator, TinyRAG/FAISS, XiaoZhi MCP, CoreIoT, and Dashboard.",
    lifespan=lifespan,
)

@app.middleware("http")
async def api_policy(request: Request, call_next):
    global latest_voice_request
    response = await protect(request, call_next, bridge.mock_mode)
    if (response.status_code < 400 and request.url.path.startswith("/api/")
            and request.headers.get("x-client-channel") == "xiaozhi"):
        latest_voice_request = utc_now()
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("GATEWAY_CORS_ORIGINS",
                  "http://localhost:3000,http://127.0.0.1:3000").split(",") if origin.strip()],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def execute_device_action(action: DeviceAction, key: str | None = None) -> CommandResponse:
    """Validate and dispatch an explicit DeviceAction through SerialBridge."""
    room_id = orchestrator.resolve_room_id(action.room)
    if not room_id or room_id == "all":
        raise HTTPException(status_code=404, detail=f"Unknown room '{action.room}'")

    device_id = orchestrator.resolve_device_id(room_id, action.device)
    if not device_id:
        raise HTTPException(
            status_code=404,
            detail=f"Device '{action.device}' not found in room '{room_id}'",
        )

    params = dict(action.params)
    if "color" in params and params["color"] is not None:
        params["color"] = orchestrator.resolve_color(str(params["color"]))

    normalized = DeviceAction(
        room=room_id,
        device=device_id,
        action=action.action,
        params=params,
        rpc_method=action.rpc_method or orchestrator.get_rpc_method(room_id, device_id),
        reason=action.reason,
    )
    try:
        ident, new_state = await bridge.commands.execute(normalized, key)
    except CommandError as exc:
        return CommandResponse(success=False, room=room_id, device=device_id,
                               message=str(exc), status=exc.status, command_id=exc.command_id)
    room_state = bridge.get_room(room_id)
    room_name = room_state.name if room_state else room_id
    resp = CommandResponse(
        success=True,
        needs_clarification=False,
        message=f"{'Simulator applied' if bridge.mock_mode else 'Firmware acknowledged'} "
                f"'{normalized.action}' on {device_id} in {room_name}.",
        room=room_id,
        device=device_id,
        state=new_state, command_id=ident, status="acknowledged",
        confirmation="simulated" if bridge.mock_mode else "firmware_output",
        reasoning=["Explicit manual/dashboard control."],
    )
    orchestrator.record_manual_action(normalized, resp)
    return resp


@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Return gateway health and active mode."""
    return {
        "status": "ok",
        "mock_serial": bridge.mock_mode,
        "rooms": list(bridge.get_rooms().keys()),
        "coordinator": {key: bridge.coordinator[key] for key in
                        ("v", "boot", "firmware", "channel", "rx_drop", "ota_state", "ota_progress")
                        if key in bridge.coordinator},
        "coreiot_connected": bool(cloud and cloud.connected),
        "coreiot_children_online": len(cloud.announced) if cloud and cloud.connected else 0,
        "llm_configured": orchestrator.planner is not None,
        "latest_voice_request": latest_voice_request,
        "telemetry_fresh_seconds": bridge.fresh_seconds,
    }


@app.get("/api/rooms", response_model=dict[str, RoomState])
async def list_rooms() -> dict[str, RoomState]:
    """Return live telemetry and device states for all rooms."""
    return bridge.get_rooms()


@app.get("/api/rooms/{room}", response_model=RoomState)
async def get_room(room: str) -> RoomState:
    """Return live state for a single room."""
    room_id = orchestrator.resolve_room_id(room)
    if not room_id or room_id == "all":
        raise HTTPException(status_code=404, detail=f"Unknown room '{room}'")
    state = bridge.get_room(room_id)
    if state is None:
        raise HTTPException(status_code=404, detail=f"Room '{room_id}' has no state")
    return state


@app.get("/api/rooms/{room}/sensors/{sensor}")
async def read_room_sensor(room: str, sensor: str) -> dict[str, Any]:
    room_id = orchestrator.resolve_room_id(room)
    if sensor not in registry["rooms"].get(room_id, {}).get("sensors", ()):
        raise HTTPException(status_code=404, detail="Unknown room or unsupported sensor")
    answer = sensor_answer(orchestrator, room_id, sensor)
    return {"success": answer.success, "value": answer.state["readings"].get(room_id),
            "updated_at": answer.state["sampled_at"].get(room_id),
            "freshness": answer.state["freshness"],
            **({"error": answer.message} if not answer.success else {})}


@app.post("/api/control", response_model=CommandResponse)
async def control_device(action: DeviceAction, idempotency_key: str | None = Header(default=None, max_length=80)) -> CommandResponse:
    """Execute an explicit room + device command."""
    if idempotency_key and not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", idempotency_key):
        raise HTTPException(status_code=422, detail="Invalid idempotency key")
    key = f"http:{caller.get()}:{idempotency_key}" if idempotency_key else None
    return await execute_device_action(action, key)


@app.post("/api/smart-command", response_model=CommandResponse)
async def smart_command(intent: UserIntent) -> CommandResponse:
    """Run TinyRAG (FAISS + Buffer Window + PIR + DHT20) on a structured intent."""
    return await orchestrator.handle_intent(intent, source="smart-command")


@app.post("/api/chat", response_model=CommandResponse)
async def smart_chat(req: ChatRequest) -> CommandResponse:
    """Parse free-form EN/VI text and execute the TinyRAG pipeline."""
    return await orchestrator.handle_text(req.text, source="chat")


@app.get("/api/tinyrag/logs", response_model=TinyRagStatusResponse)
async def get_tinyrag_logs() -> TinyRagStatusResponse:
    """Return FAISS memory stats and recent TinyRAG reasoning traces."""
    return orchestrator.get_status()


@app.get("/api/tinyrag/scenes", response_model=list[SceneDefinition])
async def list_tinyrag_scenes() -> list[SceneDefinition]:
    """Return all semantic scenes indexed in Knowledge Base FAISS."""
    return [SceneDefinition(**s) for s in orchestrator.memory.kb_faiss.list_scenes()]


@app.post("/api/tinyrag/scenes", response_model=SceneDefinition)
async def create_tinyrag_scene(req: CreateSceneRequest) -> SceneDefinition:
    """Teach TinyRAG a new custom semantic scene and persist it to FAISS."""
    import re

    slug = re.sub(r"[^a-z0-9]+", "_", req.name.lower()).strip("_") or "custom_scene"
    scene_dict = {
        "id": slug,
        "name": req.name.strip(),
        "triggers": req.triggers.strip(),
        "actions": [a.model_dump() for a in req.actions],
        "custom": True,
    }
    try:
        for action in req.actions:
            bridge.commands.registry.validate(DeviceAction(**action.model_dump()))
    except CommandError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    orchestrator.add_custom_scene(scene_dict)
    return SceneDefinition(**scene_dict)


@app.post("/api/mock/sensors/{room}", response_model=RoomState)
async def update_mock_sensors(room: str, update: MockSensorUpdate) -> RoomState:
    """Override simulated sensor readings for scenario testing (MOCK_SERIAL=true only)."""
    room_id = orchestrator.resolve_room_id(room)
    if not room_id or room_id == "all":
        raise HTTPException(status_code=404, detail=f"Unknown room '{room}'")
    try:
        return bridge.set_mock_sensors(room_id, update)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/nodes/provision", response_model=RoomState)
async def provision_node(payload: QrProvisionPayload) -> RoomState:
    """Register a new hardware node from a QR code and rebuild Knowledge Base FAISS."""
    if payload.room in registry.get("rooms", {}) or any(
        room.node_id == payload.node_id for room in bridge.get_rooms().values()
    ):
        raise HTTPException(status_code=409, detail="Room or node identifier is already registered")
    try:
        room_state = bridge.provision_node(payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    # Update in-memory registry and rebuild Knowledge Base FAISS so TinyRAG knows the new room
    devices_cfg: dict[str, Any] = {}
    for dev_name, dev_meta in room_state.devices.items():
        if isinstance(dev_meta, dict) and "color" in dev_meta:
            devices_cfg[dev_name] = {
                "type": "rgb_light",
                "rpc_method": "setRgb",
                "actions": ["on", "off", "color"],
                "aliases": [dev_name, "rgb", "light", "đèn"],
            }
        else:
            devices_cfg[dev_name] = {
                "type": "fan" if "fan" in dev_name else "light",
                "rpc_method": "setFan" if "fan" in dev_name else "setLed",
                "actions": ["on", "off"],
                "aliases": [dev_name],
            }

    updated_registry = copy.deepcopy(registry)
    updated_registry.setdefault("rooms", {})[payload.room] = {
        "name": room_state.name,
        "node_id": payload.node_id,
        "aliases": [payload.room, room_state.name.lower()],
        "sensors": payload.sensors or ["temperature", "humidity", "motion"],
        "devices": devices_cfg,
    }
    registry.clear()
    registry.update(updated_registry)
    orchestrator.rebuild_kb(registry)
    return room_state

@app.get("/api/events")
async def recent_events(limit: int = Query(default=50, ge=1, le=250), kind: str | None = None):
    return events.recent(limit, kind) if events else []


@app.get("/api/environment")
async def environment_status(request: Request):
    monitor = request.app.state.environment
    rooms = {}
    for room, state in bridge.get_rooms().items():
        model = monitor.models.get(room)
        latest = monitor.latest.get(room)
        timestamp = datetime.fromisoformat(latest["timestamp"]) if latest else None
        fresh = bool(state.online and timestamp and timestamp == state.updated_at and
                     0 <= (utc_now() - timestamp).total_seconds() <= bridge.fresh_seconds)
        inferred = fresh and latest["score"] is not None
        rooms[room] = {
            "model_status": "DEPLOYED" if model else "INVALID_MODEL" if room in monitor.invalid else "NOT_TRAINED",
            "metadata": ({key: model[key] for key in (
                "model_id", "stage", "samples", "trained_at", "cutoff", "provenance", "evaluation",
            ) if key in model} if model else None),
            "input_status": "FRESH_INFERENCE" if inferred else "FRESH_INPUT" if fresh and
                            state.sensors.temperature is not None and state.sensors.humidity is not None else
                            "UNAVAILABLE" if not timestamp or fresh or not state.online else "STALE",
            "temperature": state.sensors.temperature if fresh else None,
            "humidity": state.sensors.humidity if fresh else None,
            "sampled_at": timestamp,
            "latest": latest if inferred else None,
            "history": list(monitor.history.get(room, ())),
        }
    return {"mode": "simulator" if bridge.mock_mode else "hardware", "rooms": rooms,
            "events": events.recent(12, "anomaly") if events else []}


@app.get("/api/ota")
async def ota_status():
    return {"coordinator": bridge.coordinator, "history": events.recent(16, "ota") if events else []}


@app.post("/api/tinyrag/scenes/{scene_id}/run", response_model=CommandResponse)
async def run_scene(scene_id: str):
    for scene in orchestrator.memory.kb_faiss.list_scenes():
        if scene["id"] == scene_id:
            return await orchestrator._execute_scene({**scene, "scene_id": scene_id}, scene_id, "structured-scene")
    raise HTTPException(status_code=404, detail="Unknown scene")
