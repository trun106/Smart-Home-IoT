"""Regression cases for transport epochs, model grounding and release tooling."""

import asyncio
import importlib.util
import json
from pathlib import Path

import httpx
import pytest

from app import main
from app.ai.planner import Planner
from app.iot.coreiot_mqtt import CoreIotGateway
from app.iot.serial_bridge import SerialBridge
from app.services.commands import CommandError
from app.tinyrag.orchestrator import TinyRagOrchestrator
from tests.test_v2 import FAN, NODE, ROOM, FakeMqtt, FakeSerial, packet


@pytest.mark.asyncio
async def test_late_ack_cannot_overwrite_new_telemetry():
    bridge = SerialBridge(main.load_registry(), mock_mode=False)
    usb = FakeSerial()
    bridge._serial_conn = usb
    bridge.ack_seconds = 0.01
    packet(bridge, boot=11, seq=1, devices={"fan": False})
    with pytest.raises(CommandError, match="No application acknowledgement"):
        await bridge.commands.execute(FAN)
    first = usb.messages.get_nowait()
    packet(bridge, boot=11, seq=3, devices={"fan": False})
    packet(bridge, "ack", command_id=first["command_id"], device="fan", ok=True, state=True, node_boot=11)
    packet(bridge, boot=11, seq=2, devices={"fan": True})
    assert bridge.get_room(ROOM).devices == {"fan": False}


@pytest.mark.asyncio
async def test_node_and_coordinator_restart_stop_inflight_command():
    bridge = SerialBridge(main.load_registry(), mock_mode=False)
    usb = FakeSerial()
    bridge._serial_conn = usb
    bridge.ingest_line(b'{"type":"heartbeat","v":1,"node_id":"coordinator","boot":3}')
    packet(bridge, boot=11, seq=2, devices={"fan": False})
    request = asyncio.create_task(bridge.commands.execute(FAN))
    sent = await asyncio.wait_for(usb.messages.get(), 0.75)
    packet(bridge, "heartbeat", boot=19, seq=1, devices={"fan": False})
    packet(bridge, "ack", command_id=sent["command_id"], device="fan", ok=True, state=True, node_boot=11)
    with pytest.raises(CommandError, match="Room node restarted"):
        await request
    assert bridge.get_room(ROOM).updated_at is None
    assert bridge.get_room(ROOM).devices == {"fan": False}
    bridge.ingest_line(b'{"type":"heartbeat","v":1,"node_id":"coordinator","boot":4}')
    assert not bridge.get_room(ROOM).online
    assert bridge.get_room(ROOM).devices == {}


@pytest.mark.asyncio
async def test_mqtt_reconnect_drops_old_rpc_and_reannounces_children():
    bridge = SerialBridge(main.load_registry(), mock_mode=True)
    fake = FakeMqtt()
    transport = CoreIotGateway(bridge, fake)
    transport._set_connected(True)
    await transport.sync_once()
    transport._enqueue_rpc(b'{"device":"node_living_room","data":{"id":1,"method":"setFan","params":true}}')
    assert transport.inbox.qsize() == 1
    transport._set_connected(False)
    assert transport.inbox.empty()
    transport.add_values(NODE, {"temperature": 28}, 100)
    transport._set_connected(True)
    await transport.sync_once()
    assert sum(topic == "v1/gateway/connect" and data["device"] == NODE
               for topic, data, _ in fake.published) == 2
    assert any(data == {NODE: [{"ts": 100, "values": {"temperature": 28}}]} for _, data, _ in fake.published)
    assert bridge.get_room(ROOM).devices["fan"] is False


@pytest.mark.asyncio
async def test_unambiguous_query_negation_and_group_preserve_outputs(tmp_path):
    registry = main.load_registry()
    bridge = SerialBridge(registry, mock_mode=True)
    assistant = TinyRagOrchestrator(registry, bridge, tmp_path)
    for phrase in ("Is the living room fan on?", "Leave the living room fan on",
                   "Do not turn on the living room fan", "Turn on the fan or the LED",
                   "Turn on the living room fan tomorrow"):
        response = await assistant.handle_text(phrase)
        assert response.trace["llm_calls"] == 0
        assert bridge.get_room(ROOM).devices["fan"] is False
    result = await assistant.handle_text("Turn on the living room fan and the living room LED.")
    assert result.success and result.trace["route"] == "fast-plan"
    assert bridge.get_room(ROOM).devices["fan"] is True
    assert bridge.get_room(ROOM).devices["led"] is True


@pytest.mark.asyncio
async def test_model_cannot_change_room_direction_or_invent_parameters(tmp_path):
    registry = main.load_registry()
    bridge = SerialBridge(registry, mock_mode=True)
    assistant = TinyRagOrchestrator(registry, bridge, tmp_path)
    tampered = {"steps": [{"kind": "control", "room": "bedroom", "device": "fan", "action": "off"}]}
    def model(_request):
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(tampered)}}]})
    async with httpx.AsyncClient(base_url="https://provider.example/v1/", transport=httpx.MockTransport(model)) as http:
        assistant.planner = Planner(http, "test")
        reply = await assistant.handle_text("Kindly activate the living room fan for ventilation.")
        assert not reply.success and reply.trace["llm_calls"] == 1
        assert bridge.get_room(ROOM).devices["fan"] is False
        tampered["steps"] = [{"kind": "control", "room": "bedroom", "device": "rgb_led", "action": "color",
                              "color": "#0088FF", "brightness": 100}]
        reply = await assistant.handle_text("Kindly set bedroom RGB to blue at 17% for ambience.")
        assert not reply.success and reply.trace["llm_calls"] == 1
        assert bridge.get_room("bedroom").devices["rgb_led"]["on"] is False


@pytest.mark.asyncio
async def test_optional_function_tool_is_called_once_and_validated():
    def handler(request):
        payload = json.loads(request.content)
        assert payload["tool_choice"]["function"]["name"] == "propose_home_plan"
        return httpx.Response(200, json={"choices": [{"message": {"tool_calls": [{"function": {
            "name": "propose_home_plan", "arguments": '{"steps":[{"kind":"query","room":"bedroom","sensor":"humidity"}]}'
        }}]}}]})
    async with httpx.AsyncClient(base_url="https://provider.example/v1/", transport=httpx.MockTransport(handler)) as http:
        result = await Planner(http, "test", tool_mode=True).plan("Read bedroom humidity.", {})
        assert result.steps[0].sensor == "humidity"


def test_ota_packaging_rejects_wrong_image_and_version(tmp_path):
    path = Path(__file__).resolve().parents[2] / "scripts" / "package_ota.py"
    spec = importlib.util.spec_from_file_location("package_ota", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    image = tmp_path / "firmware.bin"
    # Synthetic image for the manifest parser. Firmware validation remains on-board.
    header = bytearray(36)
    header[0], header[3] = 0xE9, 0x20
    header[32:36] = bytes.fromhex("3254cdab")
    contents = bytes(header) + b"smart-home-coordinator@2.1.1\0"
    image.write_bytes(contents)
    assert module.package(image, "2.1.1")["fw_size"] == len(contents)
    with pytest.raises(ValueError, match="release version and title are absent"):
        module.package(image, "2.1.0")
    image.write_bytes(b"corrupted-file")
    with pytest.raises(ValueError, match="Expected an ESP32 application image"):
        module.package(image, "2.1.1")

@pytest.mark.asyncio
async def test_pinned_voice_adapter_routes_bilingual_slots_to_control(monkeypatch):
    plugin_path = Path(__file__).resolve().parents[1] / "xiaozhi_plugin/smart_home_gateway/plugin.py"
    spec = importlib.util.spec_from_file_location("voice_plugin", plugin_path)
    plugin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plugin)
    registrations = {}
    requests = []

    class Host:
        def tool(self, name, description, props):
            assert description and props
            def decorator(func):
                registrations[name] = func
                return func
            return decorator

    async def request(method, path, payload):
        requests.append((method, path, payload))
        return {"success": True, "confirmation": "simulated"}

    monkeypatch.setattr(plugin, "_http_request", request)
    plugin.register(Host())
    control = registrations["smarthome.control_device"]
    for room, device, action in (("phòng khách", "quạt", "on"), ("bedroom", "fan", "off")):
        result = json.loads(await control({"room": room, "device": device, "action": action}))
        assert result["success"] and requests[-1] == (
            "POST", "/api/control", {"room": room, "device": device, "action": action, "params": {}}
        )
