"""Fit a per-room environment model and evaluate separate labeled hardware sessions."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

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
    return sum(distance(point, model["center"], model["scale"]) >= model["cutoff"] for point in points)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--normal-start", required=True, help="ISO start of normal training session")
    parser.add_argument("--normal-end", required=True, help="ISO end of normal training session")
    parser.add_argument("--test-normal", nargs=2, metavar=("START", "END"), help="Independent normal session")
    parser.add_argument("--test-anomaly", nargs=2, metavar=("START", "END"), help="Independent anomaly session")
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
        for room, readings in training.items():
            split = len(readings) if test_normal else int(len(readings) * 0.8)
            model = fit(readings[:split])
            normal_points = normal.get(room, []) if test_normal else readings[split:]
            anomaly_points = anomaly.get(room, [])
            if test_normal and not normal_points or test_anomaly and not anomaly_points:
                raise ValueError(f"{room} has no complete hardware samples in a requested test session")
            normal_label = "independent_normal" if test_normal else "same_session_normal"
            print(f"{room}: fit={split}, {normal_label}={len(normal_points)}, false_positives={evaluate(model, normal_points)}")
            if anomaly_points:
                detected = evaluate(model, anomaly_points)
                print(f"{room}: independent_anomaly={len(anomaly_points)}, true_positives={detected}, "
                      f"false_negatives={len(anomaly_points) - detected}")
            models[room] = model
        args.output.write_text(json.dumps(models, indent=2) + "\n", encoding="utf-8")
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
