"""Unit and integration tests for FastAPI gateway, TinyRAG/FAISS, simulator, and MCP tools."""

from __future__ import annotations

import copy
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main, mcp_server
from app.iot.serial_bridge import SerialBridge
from app.tinyrag.orchestrator import TinyRagOrchestrator


@pytest.fixture()
def client(tmp_path: Path):
    """Provide a fresh TestClient with an isolated mock SerialBridge and TinyRAG index."""
    base_registry = copy.deepcopy(main.load_registry())
    main.registry.clear()
    main.registry.update(base_registry)
    fresh_bridge = SerialBridge(registry=main.registry, mock_mode=True, tick_seconds=60.0)
    main.bridge = fresh_bridge
    main.orchestrator = TinyRagOrchestrator(
        registry=main.registry,
        bridge=fresh_bridge,
        index_dir=tmp_path / "faiss_index",
    )
    with TestClient(main.app) as test_client:
        yield test_client


def test_health_and_initial_rooms(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["mock_serial"] is True
    assert set(body["rooms"]) == {"living_room", "bedroom"}

    rooms_resp = client.get("/api/rooms")
    assert rooms_resp.status_code == 200
    rooms = rooms_resp.json()
    assert rooms["living_room"]["sensors"]["motion"] is True
    assert rooms["bedroom"]["devices"]["rgb_led"]["color"] == "#FFFFFF"


def test_explicit_control_and_vietnamese_aliases(client: TestClient) -> None:
    resp = client.post(
        "/api/control",
        json={"room": "phòng khách", "device": "quạt", "action": "on"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["room"] == "living_room"
    assert data["device"] == "fan"
    assert data["state"] is True

    rgb_resp = client.post(
        "/api/control",
        json={
            "room": "bedroom",
            "device": "rgb_led",
            "action": "color",
            "params": {"color": "blue", "brightness": 75},
        },
    )
    assert rgb_resp.status_code == 200
    rgb_data = rgb_resp.json()
    assert rgb_data["state"] == {"on": True, "color": "#0088FF", "brightness": 75}


def test_smart_command_context_resolution(client: TestClient) -> None:
    resp = client.post(
        "/api/smart-command",
        json={"intent_type": "comfort", "device": "fan", "action": "on", "raw_text": "Tao nóng quá"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["room"] == "living_room"
    assert body["state"] is True
    assert any("PIR" in step for step in body["reasoning"])
    assert any("KB FAISS" in step for step in body["reasoning"])

    client.post(
        "/api/mock/sensors/living_room",
        json={"motion": False, "temperature": 25.0},
    )
    client.post(
        "/api/mock/sensors/bedroom",
        json={"motion": True, "temperature": 34.0},
    )
    resp2 = client.post(
        "/api/smart-command",
        json={"intent_type": "comfort", "device": "fan", "action": "on"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["room"] == "bedroom"

    # Reset buffer so room continuity doesn't disambiguate a brand-new ambiguous light query
    main.orchestrator.memory.buffer.clear()
    client.post("/api/mock/sensors/bedroom", json={"motion": False})
    resp3 = client.post(
        "/api/smart-command",
        json={"intent_type": "control", "device": "light", "action": "on"},
    )
    assert resp3.status_code == 200
    clarify = resp3.json()
    assert clarify["success"] is False
    assert clarify["needs_clarification"] is True


def test_tinyrag_faiss_pronoun_followup_and_group_actions(client: TestClient) -> None:
    # Verify KB FAISS files persisted on disk
    assert (main.orchestrator.index_dir / "kb.faiss").exists()
    assert (main.orchestrator.index_dir / "kb_meta.json").exists()

    observed = client.post("/api/chat", json={"text": "Tao nóng quá"}).json()
    assert not observed["success"] and observed["needs_clarification"]
    assert client.get("/api/rooms/living_room").json()["devices"]["fan"] is False

    r1 = client.post("/api/chat", json={"text": "Bật quạt phòng khách"})
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["success"] is True
    assert b1["room"] == "living_room"
    assert b1["device"] == "fan"
    assert b1["state"] is True

    # Turn 2: Pronoun follow-up -> "Tắt nó đi" resolves to living_room.fan
    r2 = client.post("/api/chat", json={"text": "Tắt nó đi"})
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["success"] is True
    assert b2["room"] == "living_room"
    assert b2["device"] == "fan"
    assert b2["state"] is False
    assert any("Buffer Window Memory" in s for s in b2["reasoning"])
    assert any("Session FAISS" in s for s in b2["reasoning"])

    # Turn 3: Group command -> "Bật hết quạt" turns ON fans in both rooms
    r3 = client.post("/api/chat", json={"text": "Bật hết quạt"})
    assert r3.status_code == 200
    b3 = r3.json()
    assert b3["success"] is True
    assert b3["room"] == "all"
    assert b3["state"]["living_room"] is True
    assert b3["state"]["bedroom"] is True

    # Check TinyRAG observability endpoint
    logs_resp = client.get("/api/tinyrag/logs")
    assert logs_resp.status_code == 200
    logs_body = logs_resp.json()
    assert logs_body["kb_documents"] >= 7
    assert logs_body["session_turns"] >= 3
    assert len(logs_body["logs"]) >= 3


def test_qr_node_provisioning_updates_kb_faiss(client: TestClient) -> None:
    before_kb = client.get("/api/tinyrag/logs").json()["kb_documents"]
    resp = client.post(
        "/api/nodes/provision",
        json={
            "node_id": "node_kitchen",
            "mac_address": "AA:BB:CC:DD:EE:FF",
            "room": "kitchen",
            "name": "Kitchen",
            "sensors": ["temperature", "humidity"],
            "devices": {"fan": False, "led": False},
        },
    )
    assert resp.status_code == 200
    assert resp.json()["room"] == "kitchen"

    after_kb = client.get("/api/tinyrag/logs").json()["kb_documents"]
    assert after_kb > before_kb

    chat_res = client.post("/api/chat", json={"text": "Turn on kitchen fan"})
    assert chat_res.status_code == 200
    assert chat_res.json()["room"] == "kitchen"
    assert chat_res.json()["state"] is True


@pytest.mark.asyncio
async def test_mcp_tools_end_to_end(tmp_path: Path) -> None:
    fresh_bridge = SerialBridge(registry=main.registry, mock_mode=True, tick_seconds=60.0)
    main.bridge = fresh_bridge
    main.orchestrator = TinyRagOrchestrator(
        registry=main.registry,
        bridge=fresh_bridge,
        index_dir=tmp_path / "mcp_faiss",
    )
    await fresh_bridge.start()
    mcp_server._TEST_TRANSPORT = httpx.ASGITransport(app=main.app)
    try:
        status = await mcp_server.get_home_status()
        assert status["success"] is True
        assert "living_room" in status["data"]

        ambiguous = await mcp_server.control_smart_device(device="fan", action="on", room=None)
        assert ambiguous["needs_clarification"] is True
        fan_res = await mcp_server.control_smart_device(device="fan", action="on", room="living_room")
        assert fan_res["success"] is True
        assert fan_res["room"] == "living_room"

        off_res = await mcp_server.control_smart_device(device="it", action="off", room=None)
        assert off_res["success"] is True
        assert off_res["room"] == "living_room"
        assert off_res["state"] is False

        rgb_res = await mcp_server.set_bedroom_rgb_light(color="xanh dương", brightness=60)
        assert rgb_res["success"] is True
        assert rgb_res["state"] == {"on": True, "color": "#0088FF", "brightness": 60}

        ask_res = await mcp_server.ask_tinyrag("turn it off")
        assert ask_res["success"] is True
        assert ask_res["room"] == "bedroom"
        assert ask_res["device"] == "rgb_led"
        assert ask_res["state"]["on"] is False
        rgb_off = await mcp_server.set_bedroom_rgb_light(color="blue", action="off")
        assert rgb_off["success"] and rgb_off["state"]["on"] is False
        invalid = await mcp_server.set_bedroom_rgb_light(color="blue", action="toggle")
        assert not invalid["success"]
    finally:
        mcp_server._TEST_TRANSPORT = None
        await fresh_bridge.stop()


def test_cross_channel_and_faiss_scenes(client: TestClient) -> None:
    # 1. Manual dashboard toggle -> XiaoZhi/TinyRAG "turn it off" resolves living_room.led
    m_res = client.post(
        "/api/control",
        json={"room": "living_room", "device": "led", "action": "on"},
    )
    assert m_res.status_code == 200
    assert m_res.json()["state"] is True

    off_res = client.post("/api/chat", json={"text": "turn it off"})
    assert off_res.status_code == 200
    assert off_res.json()["room"] == "living_room"
    assert off_res.json()["device"] == "led"
    assert off_res.json()["state"] is False

    # 2. Built-in FAISS scene: "I am going to bed now" -> Sleep Mode
    sleep_res = client.post("/api/chat", json={"text": "I am going to bed now"})
    assert sleep_res.status_code == 200
    assert sleep_res.json()["success"] is True
    assert "Sleep Mode" in sleep_res.json()["message"]
    rooms = client.get("/api/rooms").json()
    assert rooms["bedroom"]["devices"]["fan"] is True
    assert rooms["bedroom"]["devices"]["rgb_led"]["color"] == "#FFD1A3"

    # 3. Teach a custom scene to FAISS and trigger it
    teach_res = client.post(
        "/api/tinyrag/scenes",
        json={
            "name": "Party Mode",
            "triggers": "party time, quẩy lên",
            "actions": [{"room": "living_room", "device": "led", "action": "on"}],
        },
    )
    assert teach_res.status_code == 200
    assert teach_res.json()["custom"] is True

    party_res = client.post("/api/chat", json={"text": "party time"})
    assert party_res.status_code == 200
    assert "Party Mode" in party_res.json()["message"]
    assert client.get("/api/rooms").json()["living_room"]["devices"]["led"] is True


def test_dynamic_extra_sensors_end_to_end(client: TestClient) -> None:
    from app.schemas import TelemetryPayload

    pkt = TelemetryPayload(node_id="n1", room="kitchen", gas=450)
    assert pkt.model_extra == {"gas": 450}

    upd = client.post(
        "/api/mock/sensors/living_room",
        json={"gas": 320, "smoke": False},
    )
    assert upd.status_code == 200
    sensors = client.get("/api/rooms").json()["living_room"]["sensors"]
    assert sensors["gas"] == 320
    assert sensors["smoke"] is False
