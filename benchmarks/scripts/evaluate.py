"""Run a fixed command corpus against a simulator-backed gateway checkout."""

import argparse
import asyncio
from collections import Counter
import csv
from datetime import timedelta
import hashlib
import json
from pathlib import Path
from statistics import fmean
from urllib.parse import urlsplit
import os
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


def action_record(action):
    record = [action.room, action.device, action.action]
    if action.action == "color":
        record.extend([action.params.get("color"), action.params.get("brightness")])
    return tuple(record)


def percentile(values, fraction):
    values = sorted(values)
    position = (len(values) - 1) * fraction
    lo = int(position)
    hi = min(len(values) - 1, lo + 1)
    return values[lo] + (values[hi] - values[lo]) * (position - lo)


SENSOR_SEED = {
    "living_room": {"temperature": 26.25, "humidity": 51, "motion": True, "light": 200},
    "bedroom": {"temperature": 22.5, "humidity": 63},
}


def score_queries(case, result, actions):
    """Score named read results and ordered operations from actual response records."""
    payload = result.model_dump(mode="json")
    siblings = payload["state"]
    parts = siblings if isinstance(siblings, list) and all(
        isinstance(part, dict) and "success" in part for part in siblings
    ) else [payload]
    queries = []
    sequence = []
    for part in parts:
        state = part["state"]
        if isinstance(state, dict) and "sensor" in state and "readings" in state:
            queries.append({"room": part["room"], **state, "success": part["success"]})
            sequence.append("query")
        elif part.get("status") == "acknowledged" or part.get("command_id") and part["success"]:
            sequence.append("control")
    expected_queries = case.get("queries", [])
    expected_actions = case["actions"]
    expected_order = case.get("order")
    expected_freshness = case.get("freshness", "fresh")
    freshness = queries and all(
        query.get("freshness") == expected_freshness and (
            (query["success"] and bool(query.get("sampled_at"))) if expected_freshness == "fresh"
            else (not query["success"] and not query["readings"] and
                  set(query.get("missing_rooms", ())) == set(case["stale"]))
        ) for query in queries
    )
    selectors = [(query["room"], query["sensor"], query.get("aggregate")) for query in queries]
    wanted = [(query["room"], query["sensor"], query.get("aggregate")) for query in expected_queries]
    same_readings = len(queries) == len(expected_queries) and all(
        json.dumps(got["readings"], sort_keys=True, default=str) == json.dumps(want["readings"], sort_keys=True)
        or (got["readings"] == want["readings"] and all(
            isinstance(value, bool) == isinstance(want["readings"][room], bool)
            for room, value in got["readings"].items()
        ))
        for got, want in zip(queries, expected_queries)
    )
    return {
        "room_entity_correct": (
            [room for room, _, _ in selectors] == [room for room, _, _ in wanted]
            and [action[0] for action in actions] == [action[0] for action in expected_actions]
        ) if expected_queries or expected_actions else None,
        "device_entity_correct": ([action[:2] for action in actions] == [tuple(action[:2]) for action in expected_actions])
        if expected_actions else None,
        "sensor_entity_correct": ([sensor for _, sensor, _ in selectors] == [sensor for _, sensor, _ in wanted])
        if expected_queries else None,
        "answer_correct": (selectors == wanted and same_readings and all(query["success"] for query in queries))
        if expected_queries and expected_freshness == "fresh" else None,
        "query_freshness": bool(freshness and selectors == wanted) if expected_queries else None,
        "action_plan_correct": actions == list(map(tuple, expected_actions)),
        "sequence_correct": sequence == expected_order if expected_order is not None else None,
        "compound_completed": (
            result.success and sequence == expected_order and actions == list(map(tuple, expected_actions))
            and selectors == wanted and same_readings and bool(freshness)
        ) if expected_order is not None and case["outcome"] != "reject" else None,
        "clarification_correct": result.needs_clarification == case["clarification"] and not actions
        if "clarification" in case else None,
        "returned_queries": json.dumps(queries, ensure_ascii=False, separators=(",", ":")),
        "observed_order": json.dumps(sequence),
    }


async def evaluate(args, cases, scratch):
    import yaml
    from app.schemas import MockSensorUpdate, utc_now
    from app.iot.serial_bridge import SerialBridge
    from app.tinyrag.orchestrator import TinyRagOrchestrator

    registry = yaml.safe_load((args.gateway / "config" / "devices.yaml").read_text(encoding="utf-8"))
    if args.mode != "baseline":
        from app.ai.planner import Planner
        from app.ai.routing import semantic_plan
        from app.api_policy import conversation
        model_modes = {"hybrid", "cloud-only", "local-llm"}
        if args.mode in model_modes:
            from dotenv import load_dotenv
            load_dotenv(args.gateway / ".env")
            if args.mode == "local-llm" and urlsplit(os.getenv("LLM_BASE_URL", "")).hostname not in {"localhost", "127.0.0.1", "::1"}:
                raise SystemExit("Local LLM comparison requires a loopback LLM_BASE_URL")
        planner = Planner.configured() if args.mode in model_modes else None
        if args.mode in model_modes and not planner:
            raise SystemExit("Configure LLM_BASE_URL and LLM_MODEL before running a model comparison")
    else:
        planner = None

    metrics = []
    try:
        for case in cases:
            setup_started = perf_counter()
            bridge = SerialBridge(registry, mock_mode=True)
            orchestrator = TinyRagOrchestrator(registry, bridge, scratch)
            setup_ms = (perf_counter() - setup_started) * 1000
            actions = []
            dispatches = []
            llm_calls = 0
            if args.mode == "baseline":
                original = bridge.send_command

                async def send(action):
                    dispatches.append(action_record(action))
                    result = await original(action)
                    actions.append(action_record(action))
                    return result

                bridge.send_command = send
            else:
                original = bridge.commands.dispatch

                async def send(action, ident):
                    dispatches.append(action_record(action))
                    result = await original(action, ident)
                    actions.append(action_record(action))
                    return result

                bridge.commands.dispatch = send
                conversation.set(case["id"])
                if planner:
                    class MeteredPlanner:
                        async def plan(self, text, context):
                            nonlocal llm_calls
                            llm_calls += 1
                            return await planner.plan(text, context)
                    orchestrator.planner = MeteredPlanner()

            if case.get("setup"):
                await orchestrator.handle_text(case["setup"])
                actions.clear()
                dispatches.clear()
                llm_calls = 0

            if "queries" in case:
                # Identical sensor values and age in every evaluator mode.
                for room, sensors in SENSOR_SEED.items():
                    bridge.set_mock_sensors(room, MockSensorUpdate(**sensors))
                for room in case.get("stale", []):
                    bridge.rooms[room].updated_at = utc_now() - timedelta(seconds=bridge.fresh_seconds + 60)

            expected = [tuple(action) for action in case["actions"]]
            started = perf_counter()
            if args.mode in {"cloud-only", "local-llm"}:
                result = await semantic_plan(orchestrator, case["text"], "benchmark")
            else:
                result = await orchestrator.handle_text(case["text"], "benchmark")
            ms = (perf_counter() - started) * 1000
            if actions:
                actual = "control"
            elif not result.success:
                actual = "reject"
            elif isinstance(result.state, list) and result.state and all(
                isinstance(step, dict) and step.get("status") == "skipped" for step in result.state
            ):
                actual = "no_action"
            else:
                actual = "query"
            actual_slots = Counter((position, value) for action in actions for position, value in enumerate(action))
            expected_slots = Counter((position, value) for action in expected for position, value in enumerate(action))
            scored = score_queries(case, result, actions)
            exact = actual == case["outcome"] and actions == expected and not (
                Counter(dispatches) - Counter(expected)
            ) and all(scored[key] is not False for key in (
                "answer_correct", "query_freshness", "sequence_correct", "compound_completed", "clarification_correct",
            ))
            # A legacy query with no expected answer is excluded from exact
            # and valid execution denominators.
            if case["outcome"] == "query" and not case.get("queries"):
                exact = None
            metrics.append({
                **scored,
                "id": case["id"], "category": case["category"], "expected": case["outcome"],
                "actual": actual, "success": result.success,
                "intent_match": case["outcome"] == actual,
                "exact": exact,
                "clarification": result.needs_clarification,
                "slot_true": sum((actual_slots & expected_slots).values()),
                "slot_predicted": sum(actual_slots.values()), "slot_expected": sum(expected_slots.values()),
                "elapsed_ms": round(ms, 4), "initialization_ms": round(setup_ms, 4), "llm_calls": llm_calls,
                "prompt": case["text"], "expected_actions": json.dumps(expected, separators=(",", ":")),
                "actions": json.dumps(actions, separators=(",", ":")),
                "dispatches": json.dumps(dispatches, separators=(",", ":")),
                "false_actuation": bool(Counter(dispatches) - Counter(expected)),
                "route": getattr(result, "trace", {}).get("route", ""),
                "timings_ms": json.dumps(getattr(result, "trace", {}).get("timings_ms", {})),
            })
    finally:
        if planner:
            await planner.close()
    return metrics


def summarize(rows):
    latencies = [row["elapsed_ms"] for row in rows]
    safe = [row for row in rows if row["category"] == "invalid"]
    valid = [row for row in rows if row["expected"] != "reject" and row["exact"] is not None]
    ambiguous = [row for row in rows if row["category"] == "ambiguous"]
    precision = sum(row["slot_true"] for row in rows) / max(1, sum(row["slot_predicted"] for row in rows))
    recall = sum(row["slot_true"] for row in rows) / max(1, sum(row["slot_expected"] for row in rows))
    stages = {}
    for row in rows:
        for stage, milliseconds in json.loads(row["timings_ms"]).items():
            stages.setdefault(stage, []).append(milliseconds)
    def rate(key, subset=rows):
        values = [row[key] for row in subset if row[key] is not None]
        return {"correct": sum(values), "trials": len(values), "rate": fmean(values) if values else None}

    return {
        "scored": {key: rate(key) for key in (
            "exact", "room_entity_correct", "device_entity_correct", "sensor_entity_correct",
            "answer_correct", "query_freshness", "action_plan_correct", "sequence_correct",
            "compound_completed", "clarification_correct",
        )},
        "valid_execution_trials": len(valid),
        "trials": len(rows), "intent_accuracy": fmean(row["intent_match"] for row in rows),
        "exact_plan_accuracy": rate("exact")["rate"],
        "valid_execution": fmean(row["exact"] and row["success"] for row in valid) if valid else None,
        "invalid_rejection": fmean(row["actual"] == "reject" and not row["false_actuation"] for row in safe) if safe else None,
        "false_actuation_rate": fmean(row["false_actuation"] for row in rows),
        "invalid_false_actuation_rate": fmean(row["false_actuation"] for row in safe) if safe else None,
        "fast_path_rate": fmean(row["route"].startswith("fast-") for row in rows) if any(row["route"] for row in rows) else None,
        "llm_invocation_rate": fmean(row["llm_calls"] > 0 for row in rows),
        "by_category": {category: {"trials": len(subset), "exact": rate("exact", subset)["rate"]}
                        for category in sorted({row["category"] for row in rows})
                        if (subset := [row for row in rows if row["category"] == category])},
        "stage_latency_ms": {name: {"trials": len(values), "mean": fmean(values),
                                     "p50": percentile(values, .5), "p95": percentile(values, .95)}
                             for name, values in stages.items()},
        "ambiguous_clarification": fmean(row["clarification"] for row in ambiguous) if ambiguous else None,
        "slot_precision": precision, "slot_recall": recall,
        "slot_f1": 2 * precision * recall / (precision + recall) if precision + recall else 0,
        "llm_calls_per_request": fmean(row["llm_calls"] for row in rows),
        "no_llm_rate": fmean(row["llm_calls"] == 0 for row in rows),
        "initialization_p95_ms": percentile([row["initialization_ms"] for row in rows], 0.95),
        "elapsed_ms": {"min": min(latencies), "mean": fmean(latencies), "max": max(latencies),
                       "p50": percentile(latencies, 0.5), "p95": percentile(latencies, 0.95),
                       "p99": percentile(latencies, 0.99)},
    }


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway", type=Path, default=root / "gateway")
    parser.add_argument("--mode", choices=("baseline", "offline", "hybrid", "cloud-only", "local-llm"), default="offline")
    parser.add_argument("--dataset", type=Path, default=root / "benchmarks/datasets/evaluation.jsonl")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.gateway = args.gateway.resolve()
    sys.path.insert(0, str(args.gateway))
    cases = [json.loads(line) for line in args.dataset.read_text(encoding="utf-8").splitlines() if line]
    if not cases or len({case["id"] for case in cases}) != len(cases):
        parser.error("Dataset must have nonempty, unique case IDs")
    if args.output.exists() or args.output.with_suffix(".json").exists() or args.output.suffix != ".csv":
        parser.error("Use a new .csv output path to preserve all prior results")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    dataset_hash = hashlib.sha256(args.dataset.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    with TemporaryDirectory(dir=args.output.resolve().parent) as directory:
        rows = asyncio.run(evaluate(args, cases, Path(directory)))
    with args.output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    report = {"mode": args.mode, "dataset": args.dataset.name, "dataset_sha256_lf": dataset_hash,
              "transport": "simulator", **summarize(rows)}
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
