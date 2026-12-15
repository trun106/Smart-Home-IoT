"""Fit a per-room normal-environment model from captured hardware telemetry."""

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gateway"))
from app.ai.environment import FIELDS, distance, fit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--normal-start", required=True, help="UTC ISO timestamp at start of labeled normal period")
    parser.add_argument("--normal-end", required=True, help="UTC ISO timestamp at end of labeled normal period")
    args = parser.parse_args()
    rooms = defaultdict(list)
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        for room, raw in db.execute(
            "SELECT room,data FROM events WHERE kind='telemetry' AND timestamp >= ? AND timestamp < ? ORDER BY id",
            (args.normal_start, args.normal_end),
        ):
            values = json.loads(raw)
            if values["mode"] == "hardware" and all(field in values for field in FIELDS):
                rooms[room].append([values[field] for field in FIELDS])
    if not rooms:
        parser.error("Selected period has no complete hardware samples")
    models = {}
    for room, readings in rooms.items():
        split = int(len(readings) * 0.8)
        model = fit(readings[:split])
        scores = [distance(point, model["center"], model["scale"]) for point in readings[split:]]
        print(f"{room}: fit={split}, test_normal={len(scores)}, false_positives={sum(s >= model['cutoff'] for s in scores)}")
        models[room] = model
    args.output.write_text(json.dumps(models, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
