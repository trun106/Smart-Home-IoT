"""Environment model lifecycle and OTA telemetry regressions."""

from datetime import timedelta
import csv
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
import pytest

from app import main
from app.api_policy import conversation
from app.ai.environment import EnvironmentMonitor, fit, load_monitor
from app.ai.language import Language
from app.iot.coreiot_mqtt import CoreIotGateway
from app.iot.serial_bridge import SerialBridge
from app.storage.events import EventStore
from app.tinyrag.orchestrator import TinyRagOrchestrator
from tests.test_v2 import FakeMqtt, NODE, ROOM, packet


ROOT = Path(__file__).resolve().parents[2]


def test_guarded_language_references():
    language = Language(main.load_registry())
    valid = language.parse(language.normalize("If the bedroom is above 23 degrees, turn on its fan"), None)
    assert [(step.room, step.device, step.condition.value) for step in valid.plan.steps] == [
        ("bedroom", "fan", 23)
    ]
    for text in ("Turn on its fan", "If the bedroom is above 23 degrees, turn on its living room fan",
                 "Turn off that"):
        assert language.parse(language.normalize(text), None).unresolved


def test_demo_password_update_changes_only_two_macros(tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import configure_demo_passwords as passwords

    header = tmp_path / "config.local.h"
    original = b'\xef\xbb\xbf#pragma once\r\n#define SH_CHANNEL 11\r\n#define SH_AP_PASSWORD "previous"\r\n' \
               b'#define SH_WEB_PASSWORD "previous"\r\n#define SH_COORDINATOR_MAC "fixture"\r\n'
    header.write_bytes(original)
    monkeypatch.setattr(passwords, "PRIVATE", header)
    monkeypatch.setattr(passwords.sys.stdin, "isatty", lambda: True)
    entries = iter(["LabTest#1234"] * 2 + ['Local"123456'] * 2)
    monkeypatch.setattr(passwords, "getpass", lambda prompt: next(entries))
    passwords.main()
    expected = original.replace(b'SH_AP_PASSWORD "previous"', b'SH_AP_PASSWORD "LabTest#1234"').replace(
        b'SH_WEB_PASSWORD "previous"', b'SH_WEB_PASSWORD "Local\\"123456"')
    assert header.read_bytes() == expected
    assert "LabTest" not in capsys.readouterr().out

    entries = iter(["LabTest#1234"] * 4)
    with pytest.raises(SystemExit, match="Choose different passwords"):
        passwords.main()
    assert header.read_bytes() == expected


@pytest.mark.asyncio
async def test_tinyml_telemetry_reaches_gateway_sqlite_and_child_mqtt(tmp_path):
    bridge = SerialBridge(main.load_registry(), mock_mode=False)
    bus = FakeMqtt()
    cloud = CoreIotGateway(bridge, bus)
    store = EventStore(tmp_path / "events.sqlite3")
    bridge._events = store
    bridge.listeners.append(cloud.telemetry)
    try:
        packet(bridge, temperature=25, humidity=60, ml_class=0, ml_inference_us=0)
        assert bridge.get_rooms()[ROOM].sensors.model_extra == {"ml_class": 0, "ml_inference_us": 0}
        packet(bridge, temperature=None, humidity=None)
        assert bridge.get_rooms()[ROOM].sensors.model_extra == {}
        rows = store.recent(2, "telemetry")
        assert "ml_class" not in rows[0]["data"]
        assert rows[1]["data"]["ml_class"] == 0 and rows[1]["data"]["ml_inference_us"] == 0
        cloud._set_connected(True)
        await cloud.sync_once()
        samples = [sample["values"] for topic, payload, _ in bus.published
                   if topic == "v1/gateway/telemetry" for sample in payload.get(NODE, []) if "values" in sample]
        assert samples[0]["ml_class"] == 0 and samples[0]["ml_inference_us"] == 0
        assert "ml_class" not in samples[1]
    finally:
        store.close()


@pytest.mark.asyncio
async def test_comparative_temperature_query_requires_both_rooms(tmp_path):
    registry = main.load_registry()
    bridge = SerialBridge(registry, mock_mode=False)
    bridge.commands.dispatch = AsyncMock()
    assistant = TinyRagOrchestrator(registry, bridge, tmp_path)
    packet(bridge, temperature=25)
    missing = await assistant.handle_text("Phòng nào đang nóng hơn?")
    assert not missing.success and missing.status == "telemetry_unavailable"
    bridge.ingest_line(json.dumps({"v": 1, "type": "telemetry", "room": "bedroom",
                                  "node_id": "node_bedroom", "temperature": 29}).encode())
    result = await assistant.handle_text("Phòng nào đang nóng hơn?")
    assert result.success and result.state["readings"] == {"bedroom": 29}
    bridge.commands.dispatch.assert_not_awaited()


def test_tinyml_trainer_filters_samples_and_rejects_cross_room_split_overlap(tmp_path):
    database = tmp_path / "events.sqlite3"
    labels = tmp_path / "windows.csv"
    header = tmp_path / "tiny_model.h"
    report = tmp_path / "report.json"
    rows = []
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE events (timestamp TEXT, kind TEXT, room TEXT, data TEXT)")
        for day, split in enumerate(("train", "validation", "test"), 1):
            for hour, label in enumerate((0, 1)):
                rows.append((f"{split}-{label}", split, ROOM, f"2026-12-0{day}T0{hour}:00:00Z",
                             f"2026-12-0{day}T0{hour}:10:00Z", label))
                for second, temp in enumerate([24 + 5 * label] * 10 + [None, float("inf"), 90, True]):
                    db.execute("INSERT INTO events VALUES (?, 'telemetry', ?, ?)", (
                        f"2026-12-0{day}T0{hour}:00:{second:02d}+00:00", ROOM,
                        json.dumps({"mode": "hardware", "temperature": temp, "humidity": 55})))

    def train():
        with labels.open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(("session", "split", "room", "start", "end", "label"))
            writer.writerows(rows)
        return subprocess.run([sys.executable, str(ROOT / "ai/training/tinyml.py"), str(database),
                               str(labels), str(header), "--report", str(report)], capture_output=True, text=True)

    result = train()
    assert result.returncode == 0, result.stderr
    metrics = json.loads(report.read_text(encoding="utf-8"))
    assert metrics["test"]["confusion_matrix"] == [[10, 0], [0, 10]]
    assert metrics["dataset"]["train"]["invalid_samples"] == 8
    report.unlink()
    rows.append(("overlap", "test", "bedroom", "2026-12-01T07:00:00+07:00",
                 "2026-12-01T07:01:00+07:00", 0))
    result = train()
    assert result.returncode and "Overlapping capture windows" in result.stderr


def test_synthetic_training_artifacts_and_provenance(tmp_path):
    output = tmp_path / "evaluation"
    subprocess.run([sys.executable, str(ROOT / "ai/training/fit_environment.py"),
                    "--synthetic", str(ROOT / "ai/datasets/environment.synthetic.json"),
                    "--artifacts", str(output)], check=True, cwd=ROOT, capture_output=True)
    model_path = output / "models.json"
    models = json.loads(model_path.read_text(encoding="utf-8"))
    rooms = ("living_room", "bedroom")
    assert all(model["stage"] == "VALIDATED" and model["samples"] >= 30 for model in models.values())
    assert all(model["evaluation"]["pointwise"]["fn"] > 0 for model in models.values())
    assert len(list(output.glob("*.svg"))) == 6
    assert (output / "predictions.csv").read_text(encoding="utf-8").count("synthetic") == 72
    assert not load_monitor(model_path, rooms, None, None, mock=False).models
    assert set(load_monitor(model_path, rooms, None, None, mock=True).models) == set(rooms)
    models[ROOM]["scale"] = [0, 1]
    model_path.write_text(json.dumps(models), encoding="utf-8")
    monitor = load_monitor(model_path, rooms, None, None, mock=True)
    assert monitor.invalid == {ROOM}
    assert set(monitor.models) == {"bedroom"}


@pytest.mark.asyncio
async def test_ingest_persist_hysteresis_clear_and_publish(tmp_path):
    bridge = SerialBridge(main.load_registry(), mock_mode=False)
    bus = FakeMqtt()
    cloud = CoreIotGateway(bridge, bus)
    store = EventStore(tmp_path / "events.sqlite3")
    bridge._events = store
    monitor = EnvironmentMonitor(bridge.emit, {ROOM: fit([[24, 50]] * 30)}, cloud.add_values)
    bridge.listeners.extend([monitor, cloud.telemetry])
    try:
        expected = []
        for temperature in (24.8, 24.55, 24.45, None, 36, 24):
            packet(bridge, temperature=temperature, humidity=50)
            expected.append(int(bridge.get_room(ROOM).updated_at.timestamp() * 1000))
        transitions = store.recent(10, "anomaly")
        assert [event["data"]["active"] for event in transitions] == [False, True, False, True]
        assert all(event["data"]["sampled_at"] and event["data"]["model_version"] for event in transitions)
        assert [event["data"]["active"] for event in store.recent(10, "alert")] == [False, True]
        cloud._set_connected(True)
        await cloud.sync_once()
        samples = [sample for topic, payload, _ in bus.published if topic == "v1/gateway/telemetry"
                   for sample in payload.get(NODE, []) if "model_available" in sample.get("values", {})]
        assert [sample["ts"] for sample in samples] == expected
        values = [sample["values"] for sample in samples]
        assert [item.get("environment_anomaly") for item in values] == [True, True, False, None, True, False]
        assert all(item["model_available"] and item["anomaly_threshold"] == 3 for item in values)
        assert "anomaly_score" not in values[3]
    finally:
        store.close()


def test_invalid_optional_model_and_authenticated_status(tmp_path, monkeypatch):
    model_path = tmp_path / "model.json"
    model_path.write_text('{"living_room":{"center":[NaN,0]}}', encoding="utf-8")
    monkeypatch.setenv("ANOMALY_MODEL", str(model_path))
    monkeypatch.setenv("EVENT_DB", ":memory:")
    token = "viewer-token-for-testing-only"
    monkeypatch.setenv("GATEWAY_VIEWER_TOKEN", token)
    bridge = SerialBridge(main.load_registry(), mock_mode=True)
    monkeypatch.setattr(main, "bridge", bridge)
    headers = {"Authorization": f"Bearer {token}"}
    with TestClient(main.app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/environment").status_code == 401
        assert client.get("/api/ota").status_code == 401
        client.portal.call(lambda: packet(bridge, temperature=24, humidity=50))
        assert client.get("/api/environment", headers=headers).json()["rooms"][ROOM]["model_status"] == "INVALID_MODEL"
        model = EnvironmentMonitor(bridge.emit, {ROOM: fit([[24, 50]] * 30)}).models[ROOM]
        monitor = main.app.state.environment
        monitor.models[ROOM] = model
        client.portal.call(lambda: packet(bridge, temperature=24.8, humidity=50))
        assert client.get("/api/environment", headers=headers).json()["rooms"][ROOM]["input_status"] == "FRESH_INFERENCE"
        stale = bridge.get_room(ROOM).updated_at - timedelta(seconds=30)
        bridge.rooms[ROOM].updated_at = stale
        monitor.latest[ROOM]["timestamp"] = stale.isoformat()
        room = client.get("/api/environment", headers=headers).json()["rooms"][ROOM]
        assert room["input_status"] == "STALE" and room["latest"] is None

        heartbeat = {"v": 1, "type": "heartbeat", "node_id": "coordinator", "boot": 19,
                     "firmware": "3.0.1", "ota_state": "WAITING_FOR_ROOMS", "ota_target": "3.0.1"}
        for state in ("WAITING_FOR_ROOMS", "WAITING_FOR_ROOMS", "RADIO_RECOVERY_FAILED"):
            client.portal.call(bridge.ingest_line, json.dumps({**heartbeat, "ota_state": state}).encode())
        ota = client.get("/api/ota", headers=headers).json()
        assert [event["data"]["ota_state"] for event in ota["history"]] == [
            "RADIO_RECOVERY_FAILED", "WAITING_FOR_ROOMS",
        ]


@pytest.mark.asyncio
async def test_references_require_a_recent_single_confirmed_target_in_the_same_session(tmp_path):
    cfg = main.load_registry()
    assistant = TinyRagOrchestrator(cfg, SerialBridge(cfg, mock_mode=True), tmp_path)
    reference = "Switch off the appliance that I switched on"
    scope = conversation.set("local-first")
    try:
        assert (await assistant.handle_text("Turn on the living room fan")).success
        other = conversation.set("local-second")
        try:
            assert not (await assistant.handle_text(reference)).success
        finally:
            conversation.reset(other)
        turn = assistant.memory.buffer.last_control_turn()
        turn.timestamp -= timedelta(minutes=3)
        assert not (await assistant.handle_text(reference)).success
        turn.timestamp += timedelta(minutes=3)
        assert (await assistant.handle_text(reference)).status == "acknowledged"
        assert (await assistant.handle_text("Turn on both fans")).success
        assert not (await assistant.handle_text(reference)).success
        assert all(room.devices["fan"] for room in assistant.bridge.get_rooms().values())
    finally:
        conversation.reset(scope)
