"""Release checks for complete, ordered semantic plans and fresh telemetry."""

from datetime import timedelta
import importlib.util
from pathlib import Path

import httpx
import pytest

from app import main, mcp_server
from app.ai.planner import Plan
from app.ai.routing import semantic_plan
from app.iot.serial_bridge import SerialBridge
from app.schemas import CommandResponse, utc_now
from app.tinyrag.orchestrator import TinyRagOrchestrator


class Model:
    def __init__(self, steps):
        self.plan_result = Plan.model_validate({"steps": steps})
        self.calls = 0

    async def plan(self, text, context):
        self.calls += 1
        return self.plan_result


@pytest.fixture
def assistant(tmp_path):
    config = main.load_registry()
    return TinyRagOrchestrator(config, SerialBridge(config, mock_mode=True), tmp_path)


READ = {"kind": "query", "room": "bedroom", "sensor": "temperature"}
ON = {"kind": "control", "room": "living_room", "device": "fan", "action": "on"}


@pytest.mark.asyncio
@pytest.mark.parametrize("steps", [[READ], [ON], [ON, READ], [READ, ON, READ],
                                  [{**READ, "sensor": "humidity"}, ON],
                                  [{**READ, "room": "living_room"}, ON],
                                  [READ, {**ON, "action": "off"}]])
async def test_incomplete_or_altered_mixed_model_plan_has_no_dispatch(assistant, steps):
    assistant.planner = Model(steps)
    answer = await semantic_plan(assistant, "Read bedroom temperature then turn on living room fan", "test")
    assert assistant.planner.calls == 1
    assert not answer.success and answer.needs_clarification
    assert assistant.bridge.get_room("living_room").devices["fan"] is False

@pytest.mark.asyncio
async def test_complete_mixed_model_plan_and_stale_dependency(assistant):
    assistant.planner = Model([READ, ON])
    text = "Read bedroom temperature then turn on living room fan"
    bedroom = assistant.bridge.rooms["bedroom"]
    bedroom.updated_at -= timedelta(minutes=2)
    stale = await semantic_plan(assistant, text, "test")
    assert not stale.success
    assert stale.state[0]["state"]["readings"] == {}
    assert stale.state[0]["state"]["missing_rooms"] == ["bedroom"]
    assert stale.state[1]["status"] == "not_executed"
    assert not assistant.bridge.get_room("living_room").devices["fan"]

    bedroom.updated_at = utc_now()
    fresh = await semantic_plan(assistant, text, "test")
    assert fresh.success
    assert fresh.state[0]["state"]["readings"] == {"bedroom": bedroom.sensors.temperature}
    assert fresh.state[1]["status"] == "acknowledged"
    assert fresh.state[1]["command_id"]


@pytest.mark.asyncio
@pytest.mark.parametrize(("text", "step"), [
    ("Set bedroom RGB to blue at 40%", {"kind": "control", "room": "bedroom",
                                       "device": "rgb_led", "action": "color", "color": "#FF0000", "brightness": 40}),
    ("Turn on living room fan if living room temperature is above 20 degrees", ON),
    ("Turn on living room fan if living room temperature is above 20 degrees",
     {**ON, "condition": {"room": "living_room", "sensor": "temperature", "op": "lt", "value": 20}}),
    ("Turn on living room fan if living room temperature is above 20 degrees",
     {**ON, "condition": {"room": "living_room", "sensor": "temperature", "op": "gt", "value": 18}}),
    ("Which room is hottest?", {"kind": "query", "room": "all", "sensor": "temperature"}),
])
async def test_semantic_validation_rejects_changed_parameters(assistant, text, step):
    assistant.planner = Model([step])
    result = await semantic_plan(assistant, text, "test")
    assert assistant.planner.calls == 1
    assert not result.success and result.needs_clarification
    assert not assistant.bridge.get_room("living_room").devices["fan"]
    assert not assistant.bridge.get_room("bedroom").devices["rgb_led"]["on"]


@pytest.mark.asyncio
async def test_invalid_saved_scene_dispatches_no_steps(assistant):
    result = await assistant._execute_scene({
        "actions": [{"room": "living_room", "device": "fan", "action": "on"},
                    {"room": "bedroom", "device": "unknown", "action": "on"}]
    }, "run old scene", "test")
    assert not result.success and result.status == "invalid_scene"
    assert not assistant.bridge.get_room("living_room").devices["fan"]


@pytest.mark.asyncio
async def test_voice_api_dispatch_context_scene_and_stale_sensor(assistant, monkeypatch):
    monkeypatch.setattr(main, "orchestrator", assistant)
    monkeypatch.setattr(main, "bridge", assistant.bridge)
    monkeypatch.setattr(mcp_server, "_TEST_TRANSPORT", httpx.ASGITransport(app=main.app))
    assistant.planner = Model([])
    ambiguous = await mcp_server.control_smart_device(action="on", device="fan")
    assert not ambiguous["success"] and ambiguous["needs_clarification"]
    acknowledged = await mcp_server.control_smart_device(action="on", device="quạt", room="phòng khách")
    assert acknowledged["status"] == "acknowledged" and acknowledged["command_id"]
    assert (await mcp_server.ask_tinyrag("Tắt cái thiết bị vừa bật hồi nãy"))["success"]
    assert (await mcp_server.execute_scene("sleep_mode"))["success"]
    assert not (await mcp_server.execute_scene("unknown"))["success"]
    fresh = await mcp_server.query_sensor("phòng ngủ", "humidity")
    assert fresh["success"] and fresh["updated_at"]
    assistant.bridge.rooms["bedroom"].updated_at -= timedelta(minutes=2)
    stale = await mcp_server.query_sensor("bedroom", "humidity")
    assert not stale["success"] and stale["freshness"] == "unavailable" and stale["value"] is None
    assert not (await mcp_server.query_sensor("bedroom", "light"))["success"]
    assert assistant.planner.calls == 0


def load_script(relative):
    path = Path(__file__).resolve().parents[2] / relative
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_lab_evidence_keeps_runs_and_requires_reviewed_evidence(tmp_path):
    lab = load_script("scripts/lab_records.py")
    first = lab.open_run("simulator", root=tmp_path)
    second = lab.open_run("hardware", firmware="2.1.1", root=tmp_path)
    assert first != second
    with pytest.raises(ValueError, match="explicit supervised"):
        lab.record(second, "LOAD01", "PASS", "Observed fan output")
    for run in (first, second):
        (run / "ack.txt").write_text("Sanitized output", encoding="utf-8")
    lab.record(first, "LOAD01", "PASS", "Simulator output", evidence="ack.txt", operator=True)
    assert "LOAD01" in lab.summarize(tmp_path)["pending_deployment"]
    lab.record(second, "LOAD01", "PASS", "Observed fan output", evidence="ack.txt",
               command_id="abc123", operator=True)
    summary = lab.summarize(tmp_path)
    assert summary["runs"] == summary["records"] == 2
    assert "LOAD01" not in summary["pending_deployment"]
    with pytest.raises(ValueError, match="no credentials"):
        lab.record(second, "LOAD01", "FAIL", "token=example", operator=True)


def test_benchmark_scores_value_entity_and_freshness_separately():
    scorer = load_script("benchmarks/scripts/evaluate.py")
    case = {"queries": [{"room": "bedroom", "sensor": "temperature", "readings": {"bedroom": 22.5}}],
            "actions": [], "outcome": "query"}
    reply = CommandResponse(success=True, room="bedroom", message="Test reading", state={
        "sensor": "temperature", "readings": {"bedroom": 15.0}, "freshness": "fresh",
        "sampled_at": {"bedroom": "2026-01-01T00:00:00Z"},
    })
    score = scorer.score_queries(case, reply, [])
    assert score["sensor_entity_correct"] and score["query_freshness"]
    assert not score["answer_correct"]
    reply.state["readings"]["bedroom"] = 22.5
    del reply.state["freshness"]
    score = scorer.score_queries(case, reply, [])
    assert score["answer_correct"] and not score["query_freshness"]
