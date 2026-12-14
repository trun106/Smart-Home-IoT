"""Run a fixed command corpus against a simulator-backed gateway checkout."""

import argparse
import asyncio
from collections import Counter
import csv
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


async def evaluate(args, cases, scratch):
    import yaml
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
            metrics.append({
                "id": case["id"], "category": case["category"], "expected": case["outcome"],
                "actual": actual, "success": result.success,
                "intent_match": case["outcome"] == actual,
                "exact": actual == case["outcome"] and actions == expected,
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
    valid = [row for row in rows if row["expected"] != "reject"]
    ambiguous = [row for row in rows if row["category"] == "ambiguous"]
    precision = sum(row["slot_true"] for row in rows) / max(1, sum(row["slot_predicted"] for row in rows))
    recall = sum(row["slot_true"] for row in rows) / max(1, sum(row["slot_expected"] for row in rows))
    stages = {}
    for row in rows:
        for stage, milliseconds in json.loads(row["timings_ms"]).items():
            stages.setdefault(stage, []).append(milliseconds)
    return {
        "trials": len(rows), "intent_accuracy": fmean(row["intent_match"] for row in rows),
        "exact_plan_accuracy": fmean(row["exact"] for row in rows),
        "valid_execution": fmean(row["exact"] and row["success"] for row in valid),
        "invalid_rejection": fmean(row["actual"] == "reject" for row in safe) if safe else None,
        "false_actuation_rate": fmean(row["false_actuation"] for row in rows),
        "invalid_false_actuation_rate": fmean(row["false_actuation"] for row in safe) if safe else None,
        "fast_path_rate": fmean(row["route"].startswith("fast-") for row in rows) if any(row["route"] for row in rows) else None,
        "llm_invocation_rate": fmean(row["llm_calls"] > 0 for row in rows),
        "by_category": {category: {"trials": len(subset), "exact": fmean(row["exact"] for row in subset)}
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
