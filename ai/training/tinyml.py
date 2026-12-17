"""Train, evaluate and export a small linear classifier for the ESP32-S3."""

import argparse
import csv
import json
import math
import sqlite3
from collections import defaultdict
from pathlib import Path
from statistics import fmean, pstdev
from struct import pack, unpack

if __package__:
    from .fit_environment import ROOMS, sample_valid, utc_window
else:
    from fit_environment import ROOMS, sample_valid, utc_window


SPLITS = ("train", "validation", "test")
WINDOW_FIELDS = ("session", "split", "room", "start", "end", "label")


def collect(database, labels, summary=None):
    folds = defaultdict(list)
    sessions = {}
    windows = []
    rejected = dict.fromkeys(SPLITS, 0)
    with (
        sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db,
        labels.open(encoding="utf-8-sig", newline="") as file,
    ):
        reader = csv.DictReader(file)
        if not reader.fieldnames or not set(WINDOW_FIELDS).issubset(reader.fieldnames):
            raise ValueError("Expected session,split,room,start,end,label in the CSV header")
        for row in reader:
            if any(row[key] is None for key in WINDOW_FIELDS):
                raise ValueError(f"Incomplete capture window at CSV row {reader.line_num}")
            session, split, room, start, end, label = (row[key].strip() for key in WINDOW_FIELDS)
            if not session.strip() or split not in SPLITS or label not in {"0", "1"} or room not in ROOMS:
                raise ValueError(f"Invalid window for {session}")
            start, end = utc_window(start, end)
            if sessions.setdefault(session, split) != split:
                raise ValueError(f"Session {session} crossed dataset splits")
            if any(start < old_end and end > old_start and (room == old_room or split != old_split)
                   for old_start, old_end, old_room, old_split in windows):
                raise ValueError(f"Overlapping capture windows for {session}")
            windows.append((start, end, room, split))
            for raw, in db.execute(
                "SELECT data FROM events WHERE kind='telemetry' AND room=? AND timestamp>=? AND timestamp<?",
                (room, start, end),
            ):
                packet = json.loads(raw)
                if not isinstance(packet, dict) or packet.get("mode") != "hardware":
                    continue
                point = (packet.get("temperature"), packet.get("humidity"))
                if sample_valid(point):
                    folds[split].append((*point, int(label)))
                else:
                    rejected[split] += 1
    for split in SPLITS:
        counts = {name: sum(row[2] == label for row in folds[split])
                  for label, name in enumerate(("normal", "warm"))}
        if min(counts.values()) < 10:
            raise ValueError(f"{split} needs at least 10 complete samples of each class")
        if summary is not None:
            summary[split] = {**counts, "invalid_samples": rejected[split],
                              "sessions": sum(value == split for value in sessions.values())}
    return folds


def train(rows):
    coefficients = []
    intercept = 0
    for feature in (0, 1):
        mean0, mean1 = (fmean(row[feature] for row in rows if row[2] == label) for label in (0, 1))
        scale = max(0.2, pstdev(row[feature] for row in rows))
        coefficient = 2 * (mean1 - mean0) / (scale * scale)
        coefficients.append(coefficient)
        intercept -= coefficient * (mean0 + mean1) / 2
    return *coefficients, intercept


def evaluate(rows, predict):
    matrix = [[0, 0], [0, 0]]
    for temp, humidity, label in rows:
        matrix[label][int(predict(temp, humidity))] += 1
    (tn, fp), (fn, tp) = matrix
    return {"n": len(rows), "confusion_matrix": matrix, "accuracy": (tn + tp) / len(rows),
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / max(1, 2 * tp + fp + fn)}


def float32(value):
    return unpack("<f", pack("<f", value))[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("header", type=Path)
    parser.add_argument("--report", type=Path, help="Write evaluation metrics to a new JSON file")
    args = parser.parse_args()
    if args.report and (args.report.exists() or args.report.resolve() == args.header.resolve()):
        parser.error("Choose a new report path separate from the header")
    dataset = {}
    try:
        folds = collect(args.database, args.labels, dataset)
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.error(str(error))
    temp, rh, intercept = train(folds["train"])
    if not all(math.isfinite(value) for value in (temp, rh, intercept)):
        parser.error("Model coefficients are not finite")
    temp, rh, intercept = map(float32, (temp, rh, intercept))

    def predict(t, h):
        dot = float32(float32(temp * float32(t)) + float32(rh * float32(h)))
        return float32(dot + intercept) >= 0

    majority = sum(row[2] for row in folds["train"]) > len(folds["train"]) / 2
    header = "#pragma once\n"
    header += f"constexpr float mlTemperature = {temp:.9e}f;\n"
    header += f"constexpr float mlHumidity = {rh:.9e}f;\n"
    header += f"constexpr float mlIntercept = {intercept:.9e}f;\n"
    args.header.write_text(header, encoding="ascii")
    report = json.dumps({"dataset": dataset, "validation": evaluate(folds["validation"], predict),
                      "test": evaluate(folds["test"], predict),
                      "baseline": evaluate(folds["test"], lambda *_: majority),
                      "coefficients": {"temperature": temp, "humidity": rh, "intercept": intercept},
                      "model_parameters": 3, "model_parameter_bytes": 12,
                      "header_bytes": args.header.stat().st_size}, indent=2)
    if args.report:
        with args.report.open("x", encoding="utf-8") as output:
            output.write(report + "\n")
    print(report)


if __name__ == "__main__":
    main()
