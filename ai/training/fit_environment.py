"""Fit a per-room environment model and evaluate separate labeled hardware sessions."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from statistics import fmean, median
import sys
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
from app.ai.environment import FIELDS, distance, fit


def read_window(db, window):
    rooms = defaultdict(list)
    for room, raw in db.execute(
        "SELECT room,data FROM events WHERE kind='telemetry' AND timestamp >= ? AND timestamp < ? ORDER BY id",
        window,
    ):
        values = json.loads(raw)
        if values.get("mode") == "hardware" and all(values.get(field) is not None for field in FIELDS):
            rooms[room].append([values[field] for field in FIELDS])
    return rooms


def utc_window(start, end):
    before, after = datetime.fromisoformat(start.replace("Z", "+00:00")), datetime.fromisoformat(end.replace("Z", "+00:00"))
    if not before.tzinfo or not after.tzinfo or before >= after:
        raise ValueError("Use ordered ISO timestamps with a timezone for each session")
    return before.astimezone(timezone.utc).isoformat(), after.astimezone(timezone.utc).isoformat()


def evaluate(model, points):
    flagged = 0
    latency = []
    for point in points:
        start = perf_counter_ns()
        flagged += distance(point, model["center"], model["scale"]) >= model["cutoff"]
        latency.append((perf_counter_ns() - start) / 1000)
    return flagged, latency


def metrics(model, normal, anomaly):
    fp, normal_latency = evaluate(model, normal)
    tp, anomaly_latency = evaluate(model, anomaly)
    tn, fn = len(normal) - fp, len(anomaly) - tp
    samples = sorted(normal_latency + anomaly_latency)
    def ratio(a, b):
        return a / b if b else None
    return {
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "accuracy": ratio(tp + tn, len(normal) + len(anomaly)),
        "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn), "false_positive_rate": ratio(fp, fp + tn),
        "inference_us": (dict(count=len(samples), min=samples[0], max=samples[-1], mean=fmean(samples),
                              median=median(samples), p95=samples[(len(samples) * 95 + 99) // 100 - 1])
                         if samples else None),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--normal-start", required=True, help="ISO start of normal training session")
    parser.add_argument("--normal-end", required=True, help="ISO end of normal training session")
    parser.add_argument("--test-normal", nargs=2, metavar=("START", "END"), help="Independent normal session")
    parser.add_argument("--test-anomaly", nargs=2, metavar=("START", "END"), help="Independent anomaly session")
    parser.add_argument("--metrics", type=Path, help="Write per-room holdout results to a new JSON file")
    args = parser.parse_args()
    try:
        train = utc_window(args.normal_start, args.normal_end)
        test_normal = utc_window(*args.test_normal) if args.test_normal else None
        test_anomaly = utc_window(*args.test_anomaly) if args.test_anomaly else None
        windows = sorted(window for window in (train, test_normal, test_anomaly) if window)
        if any(earlier[1] > later[0] for earlier, later in zip(windows, windows[1:])):
            raise ValueError("Training and test windows must be disjoint")
        if test_anomaly and not test_normal:
            raise ValueError("Provide a separate normal holdout with the labeled anomaly holdout")
        with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
            training = read_window(db, train)
            normal = read_window(db, test_normal) if test_normal else {}
            anomaly = read_window(db, test_anomaly) if test_anomaly else {}
        if not training:
            raise ValueError("Selected training period has no complete hardware samples")

        models = {}
        results = {}
        for room, readings in training.items():
            split = len(readings) if test_normal else int(len(readings) * 0.8)
            model = fit(readings[:split])
            normal_points = normal.get(room, []) if test_normal else readings[split:]
            anomaly_points = anomaly.get(room, [])
            if test_normal and not normal_points or test_anomaly and not anomaly_points:
                raise ValueError(f"{room} has no complete hardware samples in a requested test session")
            normal_label = "independent_normal" if test_normal else "same_session_normal"
            results[room] = {"training_samples": split, normal_label: len(normal_points),
                             "independent_anomaly": len(anomaly_points),
                             **metrics(model, normal_points, anomaly_points)}
            print(json.dumps({room: results[room]}))
            models[room] = model
        args.output.write_text(json.dumps(models, indent=2) + "\n", encoding="utf-8")
        if args.metrics:
            with args.metrics.open("x", encoding="utf-8") as output:
                json.dump({"features": FIELDS, "model": "per-room standardized distance",
                           "training_window_utc": train, "normal_window_utc": test_normal,
                           "anomaly_window_utc": test_anomaly, "rooms": results}, output, indent=2)
                output.write("\n")
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
