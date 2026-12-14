"""Run a fixed command corpus against a simulator-backed gateway checkout."""

import argparse
import asyncio
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import fmean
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


async def evaluate(args, cases, scratch):
    import yaml
    from app.iot.serial_bridge import SerialBridge
    from app.tinyrag.orchestrator import TinyRagOrchestrator

    registry = yaml.safe_load((args.gateway / "config" / "devices.yaml").read_text(encoding="utf-8"))
    if args.mode != "baseline":
        from app.ai.planner import Planner
        from app.ai.routing import semantic_plan
        from app.api_policy import conversation
        planner = Planner.configured() if args.mode in {"hybrid", "cloud-only"} else None
        if args.mode in {"hybrid", "cloud-only"} and not planner:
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
            llm_calls = 0
            if args.mode == "baseline":
                original = bridge.send_command

                async def send(action):
                    result = await original(action)
                    actions.append(action_record(action))
                    return result

                bridge.send_command = send
            else:
                original = bridge.commands.dispatch

                async def send(action, ident):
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
                llm_calls = 0

            expected = [tuple(action) for action in case["actions"]]
            started = perf_counter()
            if args.mode == "cloud-only":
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
            metrics.append({
                "id": case["id"], "category": case["category"], "expected": case["outcome"],
                "actual": actual, "success": result.success,
                "intent_match": case["outcome"] == actual,
                "exact": actual == case["outcome"] and actions == expected,
                "clarification": result.needs_clarification,
                "slot_true": sum((actual_slots & expected_slots).values()),
                "slot_predicted": sum(actual_slots.values()), "slot_expected": sum(expected_slots.values()),
                "elapsed_ms": round(ms, 4), "initialization_ms": round(setup_ms, 4), "llm_calls": llm_calls,
                "actions": json.dumps(actions, separators=(",", ":")),
            })
    finally:
        if planner:
            await planner.close()
    return metrics


def summarize(rows):
    latencies = [row["elapsed_ms"] for row in rows]
    safe = [row for row in rows if row["category"] == "invalid"]
    valid = [row for row in rows if row["expected"] != "reject"]
    ambiguous = [row for row in rows if row["category"] == "ambiguous"]
    precision = sum(row["slot_true"] for row in rows) / max(1, sum(row["slot_predicted"] for row in rows))
    recall = sum(row["slot_true"] for row in rows) / max(1, sum(row["slot_expected"] for row in rows))
    return {
        "trials": len(rows), "intent_accuracy": fmean(row["intent_match"] for row in rows),
        "exact_plan_accuracy": fmean(row["exact"] for row in rows),
        "valid_execution": fmean(row["exact"] and row["success"] for row in valid),
        "invalid_rejection": fmean(row["actual"] == "reject" for row in safe),
        "ambiguous_clarification": fmean(row["clarification"] for row in ambiguous),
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
    parser.add_argument("--mode", choices=("baseline", "offline", "hybrid", "cloud-only"), default="offline")
    parser.add_argument("--dataset", type=Path, default=root / "benchmarks/datasets/evaluation.jsonl")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.gateway = args.gateway.resolve()
    sys.path.insert(0, str(args.gateway))
    cases = [json.loads(line) for line in args.dataset.read_text(encoding="utf-8").splitlines() if line]
    with TemporaryDirectory(dir=args.output.resolve().parent) as directory:
        rows = asyncio.run(evaluate(args, cases, Path(directory)))
    with args.output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    report = summarize(rows)
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
