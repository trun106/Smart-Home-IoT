"""FastAPI entry point (REST API for local dashboard, MCP tools, TinyRAG, and QR scan)."""

from __future__ import annotations

import copy
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.iot.serial_bridge import SerialBridge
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


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Start and cleanly shut down the SerialBridge background loop."""
    await bridge.start()
    try:
        yield
    finally:
        await bridge.stop()


app = FastAPI(
    title="Smart-Home-IoT Local Gateway",
    version="0.2.0",
    description="Local FastAPI gateway bridging ESP32/Simulator, TinyRAG/FAISS, XiaoZhi MCP, CoreIoT, and Dashboard.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def execute_device_action(action: DeviceAction) -> CommandResponse:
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
    new_state = await bridge.send_command(normalized)
    room_state = bridge.get_room(room_id)
    room_name = room_state.name if room_state else room_id
    resp = CommandResponse(
        success=True,
        needs_clarification=False,
        message=f"Executed '{normalized.action}' on {device_id} in {room_name}.",
        room=room_id,
        device=device_id,
        state=new_state,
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


@app.post("/api/control", response_model=CommandResponse)
async def control_device(action: DeviceAction) -> CommandResponse:
    """Execute an explicit room + device command."""
    return await execute_device_action(action)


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
    room_state = bridge.provision_node(payload)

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
