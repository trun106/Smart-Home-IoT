"""Train, evaluate and export a small linear classifier for the ESP32-S3."""

import argparse
import csv
import json
import math
import sqlite3
from collections import defaultdict
from pathlib import Path
from statistics import fmean, pstdev


def collect(database, labels):
    folds = defaultdict(list)
    sessions = {}
    windows = defaultdict(list)
    with (
        sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db,
        labels.open(encoding="utf-8", newline="") as file,
    ):
        for row in csv.DictReader(file):
            session, split, room, start, end, label = (
                row[key] for key in ("session", "split", "room", "start", "end", "label")
            )
            if not session or split not in {"train", "validation", "test"} or label not in {"0", "1"} or start >= end:
                raise ValueError(f"Invalid window for {session}")
            if sessions.setdefault(session, split) != split:
                raise ValueError(f"Session {session} crossed dataset splits")
            if any(start < old_end and end > old_start for old_start, old_end in windows[room]):
                raise ValueError(f"Overlapping capture windows for {room}")
            windows[room].append((start, end))
            for raw, in db.execute(
                "SELECT data FROM events WHERE kind='telemetry' AND room=? AND timestamp>=? AND timestamp<?",
                (room, start, end),
            ):
                packet = json.loads(raw)
                if packet["mode"] == "hardware" and all(key in packet for key in ("temperature", "humidity")):
                    folds[split].append((packet["temperature"], packet["humidity"], int(label)))
    for split in ("train", "validation", "test"):
        counts = [sum(row[2] == label for row in folds[split]) for label in (0, 1)]
        if min(counts) < 10:
            raise ValueError(f"{split} needs at least 10 complete samples of each class")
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
            "f1": 2 * tp / max(1, 2 * tp + fp + fn)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("header", type=Path)
    args = parser.parse_args()
    folds = collect(args.database, args.labels)
    temp, rh, intercept = train(folds["train"])
    if not all(math.isfinite(value) for value in (temp, rh, intercept)):
        parser.error("Model coefficients are not finite")
    def predict(t, h):
        return temp * t + rh * h + intercept >= 0
    majority = sum(row[2] for row in folds["train"]) > len(folds["train"]) / 2
    header = "#pragma once\n"
    header += f"constexpr float mlTemperature = {temp:.9e}f;\n"
    header += f"constexpr float mlHumidity = {rh:.9e}f;\n"
    header += f"constexpr float mlIntercept = {intercept:.9e}f;\n"
    args.header.write_text(header, encoding="ascii")
    print(json.dumps({"validation": evaluate(folds["validation"], predict),
                      "test": evaluate(folds["test"], predict),
                      "baseline": evaluate(folds["test"], lambda *_: majority),
                      "model_parameters": 3, "model_parameter_bytes": 12,
                      "header_bytes": args.header.stat().st_size}, indent=2))


if __name__ == "__main__":
    main()
