"""Fit a per-room environment model and evaluate separate labeled hardware sessions."""

import argparse
import csv
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from statistics import fmean, median
import subprocess
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "gateway"))
from app.ai.environment import ALGORITHM, FIELDS, SCHEMA_VERSION, UNITS, alarm_active, distance, fit, sample_valid, validate_model
if __package__:
    from .environment_figures import figures
else:
    from environment_figures import figures

ROOMS = ("living_room", "bedroom")
SESSIONS = ("normal_training", "normal_test", "anomaly_test")


def read_window(db, window):
    rooms = defaultdict(list)
    for timestamp, room, raw in db.execute(
        "SELECT timestamp,room,data FROM events WHERE kind='telemetry' AND timestamp >= ? AND timestamp < ? ORDER BY id",
        window,
    ):
        values = json.loads(raw)
        point = [values.get(field) for field in FIELDS]
        if values.get("mode") == "hardware" and room in ROOMS and sample_valid(point):
            rooms[room].append((timestamp, point))
    return rooms


def utc_window(start, end):
    before, after = datetime.fromisoformat(start.replace("Z", "+00:00")), datetime.fromisoformat(end.replace("Z", "+00:00"))
    if not before.tzinfo or not after.tzinfo or before >= after:
        raise ValueError("Use ordered ISO timestamps with a timezone for each session")
    return before.astimezone(timezone.utc).isoformat(), after.astimezone(timezone.utc).isoformat()


def classification(rows, key):
    tp = sum(row[key] and row["label"] for row in rows)
    tn = sum(not row[key] and not row["label"] for row in rows)
    fp = sum(row[key] and not row["label"] for row in rows)
    fn = sum(not row[key] and row["label"] for row in rows)

    def ratio(a, b):
        return a / b if b else None

    return {
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "accuracy": ratio(tp + tn, len(rows)),
        "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn), "false_positive_rate": ratio(fp, fp + tn),
    }


def distribution(values):
    ordered = sorted(values)
    return (dict(count=len(ordered), min=ordered[0], max=ordered[-1], mean=fmean(ordered), median=median(ordered),
                 p95=ordered[(len(ordered) * 95 + 99) // 100 - 1]) if ordered else None)


def evaluate(model, normal, anomaly):
    holdout = sorted([(ts, False, values) for ts, values in normal] +
                     [(ts, True, values) for ts, values in anomaly])
    rows = []
    active = False
    for timestamp, label, values in holdout:
        start = perf_counter_ns()
        score = distance(values, model["center"], model["scale"])
        pointwise = score >= model["cutoff"]
        active = alarm_active(score, model["cutoff"], active)
        rows.append({"timestamp": timestamp, "label": label, "score": score,
                     "pointwise": pointwise, "hysteresis": active,
                     "inference_us": (perf_counter_ns() - start) / 1000})
    return {
        "pointwise": classification(rows, "pointwise"), "hysteresis": classification(rows, "hysteresis"),
        "inference_us": distribution([row["inference_us"] for row in rows]),
        "normal_scores": distribution([row["score"] for row in rows if not row["label"]]),
        "anomaly_scores": distribution([row["score"] for row in rows if row["label"]]),
    }, rows


def check_windows(windows):
    ordered = sorted(window for window in windows if window)
    if not ordered or any(a[1] > b[0] for a, b in zip(ordered, ordered[1:])):
        raise ValueError("Training and test windows must be disjoint")


def read_experiment(directory):
    windows, sessions = [], []
    for label in SESSIONS:
        path = directory / label
        manifest = json.loads((path / "session.json").read_text(encoding="utf-8"))
        if (manifest["session"] != label or manifest["provenance"] != "hardware" or
                manifest["experiment"] != directory.name):
            raise ValueError("Unexpected session metadata")
        window = utc_window(*manifest["window_utc"])
        values = defaultdict(list)
        with (path / "samples.csv").open(encoding="utf-8", newline="") as rows:
            for row in csv.DictReader(rows):
                if row["mode"] != "hardware" or row["session"] != label or row["room"] not in ROOMS:
                    raise ValueError("Unexpected session CSV origin")
                if not window[0] <= row["timestamp"] < window[1]:
                    raise ValueError("Sample outside documented session")
                if any(not row[field] for field in FIELDS):
                    continue
                point = [float(row[field]) for field in FIELDS]
                if sample_valid(point):
                    values[row["room"]].append((row["timestamp"], point))
        windows.append(window)
        sessions.append(values)
    return windows, sessions


def read_synthetic(path):
    fixture = json.loads(path.read_text(encoding="utf-8"))
    if fixture["provenance"] != "synthetic":
        raise ValueError("Use an explicitly synthetic fixture")
    windows, sessions = [], []
    for label in SESSIONS:
        session = fixture["sessions"][label]
        start = datetime.fromisoformat(session["start"])
        values = {}
        count = 0
        for room in ROOMS:
            points = session["rooms"][room]
            count = max(count, len(points))
            values[room] = [((start + timedelta(seconds=i)).isoformat(), point) for i, point in enumerate(points)]
        windows.append(utc_window(start.isoformat(), (start + timedelta(seconds=count)).isoformat()))
        sessions.append(values)
    return windows, sessions


def source_commit():
    source = ROOT / "SOURCE_COMMIT.txt"
    if source.is_file():
        return source.read_text(encoding="ascii").strip()
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def write_json(path, data):
    with path.open("x", encoding="utf-8") as output:
        output.write(json.dumps(data, indent=2, allow_nan=False) + "\n")


def train(windows, sessions, provenance, rooms=ROOMS):
    check_windows(windows)
    training, normal, anomaly = sessions
    models, results, rows = {}, {}, []
    commit = source_commit()
    for room in rooms:
        train_rows = training.get(room, [])
        if len(train_rows) < 30:
            raise ValueError(f"{room}: collect at least 30 representative normal training samples")
        if any(window and not values.get(room) for window, values in zip(windows[1:], sessions[1:])):
            raise ValueError(f"{room}: no complete samples for a holdout session")
        raw = fit([point for _, point in train_rows])
        identity = hashlib.sha256(json.dumps([room, provenance, windows[0], train_rows],
                                             sort_keys=True).encode()).hexdigest()[:16]
        evaluation, predictions = evaluate(raw, normal.get(room, []), anomaly.get(room, []))
        validated = bool(normal.get(room) and anomaly.get(room))
        results[room] = {"training_samples": len(train_rows), "normal_test_samples": len(normal.get(room, [])),
                         "anomaly_test_samples": len(anomaly.get(room, [])), **evaluation}
        for row in predictions:
            rows.append({"provenance": provenance, "room": room, "threshold": raw["cutoff"], **row})
        model = {**raw, "schema_version": SCHEMA_VERSION, "model_id": identity, "room": room,
                 "algorithm": ALGORITHM, "features": list(FIELDS), "units": list(UNITS),
                 "stage": "VALIDATED" if validated else "TRAINED", "provenance": provenance,
                 "training_window_utc": list(windows[0]), "trained_at": datetime.now(timezone.utc).isoformat(),
                 "evaluation": evaluation if validated else None, "source_commit": commit}
        models[room] = validate_model(room, model)
    return models, results, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--experiment", type=Path)
    parser.add_argument("--synthetic", type=Path, help="Explicit synthetic fixture for simulator-only validation")
    parser.add_argument("--artifacts", type=Path, help="New directory for model, predictions and report figures")
    parser.add_argument("--normal-start")
    parser.add_argument("--normal-end")
    parser.add_argument("--test-normal", nargs=2, metavar=("START", "END"))
    parser.add_argument("--test-anomaly", nargs=2, metavar=("START", "END"))
    parser.add_argument("--metrics", type=Path, help="Write holdout results to a new JSON file")
    args = parser.parse_args()
    try:
        if sum(bool(value) for value in (args.database, args.experiment, args.synthetic)) != 1:
            raise ValueError("Choose one input: SQLite database, --experiment or --synthetic")
        if not (args.output or args.artifacts):
            raise ValueError("Specify a model output or --artifacts")
        provenance = "synthetic" if args.synthetic else "hardware"
        if args.synthetic or args.experiment:
            windows, sessions = read_synthetic(args.synthetic) if args.synthetic else read_experiment(args.experiment)
        else:
            if not args.normal_start or not args.normal_end or args.test_anomaly and not args.test_normal:
                raise ValueError("Supply a training window and independent normal holdout before anomaly holdout")
            windows = [utc_window(args.normal_start, args.normal_end),
                       utc_window(*args.test_normal) if args.test_normal else None,
                       utc_window(*args.test_anomaly) if args.test_anomaly else None]
            with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
                sessions = [read_window(db, window) if window else {} for window in windows]
        models, results, rows = train(windows, sessions, provenance)
        summary = {"features": FIELDS, "algorithm": ALGORITHM, "provenance": provenance,
                   "windows_utc": dict(zip(SESSIONS, windows)), "rooms": results,
                   "latency_boundary": "distance and both decision rules, perf_counter_ns, microseconds",
                   "hysteresis_boundary": "holdout in timestamp order; initial alarm inactive"}
        if args.output:
            write_json(args.output, models)
        if args.metrics:
            write_json(args.metrics, summary)
        if args.artifacts:
            args.artifacts.mkdir(parents=True)
            write_json(args.artifacts / "models.json", models)
            write_json(args.artifacts / "evaluation.json", summary)
            if rows:
                with (args.artifacts / "predictions.csv").open("x", newline="", encoding="utf-8") as file:
                    writer = csv.DictWriter(file, tuple(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
                figures(args.artifacts, results, rows, provenance)
        print(json.dumps(summary, indent=2))
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
