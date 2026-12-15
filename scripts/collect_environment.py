"""Export new hardware telemetry from the running gateway's SQLite event log."""

import argparse
import csv
import json
from pathlib import Path
import sqlite3
from time import monotonic, sleep
from collections import Counter
from datetime import datetime, timedelta, timezone
from statistics import median
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]

FIELDS = ("temperature", "humidity", "motion", "light")
ROOMS = ("living_room", "bedroom")
SESSIONS = ("normal_training", "normal_test", "anomaly_test")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def interval_summary(timestamps):
    dates = sorted(datetime.fromisoformat(value) for value in timestamps)
    gaps = [(right - left).total_seconds() for left, right in zip(dates, dates[1:])]
    return {
        "range_utc": [dates[0].isoformat(), dates[-1].isoformat()] if dates else None,
        "sampling_seconds": {"min": min(gaps), "median": median(gaps), "max": max(gaps)} if gaps else None,
    }


def summarize(database, experiments):
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute("SELECT timestamp,room,data FROM events WHERE kind='telemetry' ORDER BY id")
        rooms = {}
        for timestamp, room, raw in rows:
            values = json.loads(raw)
            if values.get("mode") != "hardware" or room not in ROOMS:
                continue
            stats = rooms.setdefault(room, {"timestamps": [], "missing": Counter(), "complete_pairs": 0,
                                            "complete_all_fields": 0})
            stats["timestamps"].append(timestamp)
            stats["missing"].update(field for field in FIELDS if values.get(field) is None)
            stats["complete_pairs"] += all(values.get(field) is not None for field in FIELDS[:2])
            stats["complete_all_fields"] += all(values.get(field) is not None for field in FIELDS)
        result = {}
        for room, stats in rooms.items():
            timestamps = stats.pop("timestamps")
            result[room] = {**stats, "rows": len(timestamps), **interval_summary(timestamps)}
    labels = []
    for path in sorted(experiments.glob("*/*/session.json")):
        session = json.loads(path.read_text(encoding="utf-8"))
        labels.append({key: session[key] for key in ("experiment", "session", "window_utc", "samples")})
    return {"mode": "hardware", "rooms": result, "documented_sessions": labels}


def capture_session(database, experiment, label, seconds):
    directory = experiment / label
    directory.mkdir()
    start = utc_now()
    count = capture(database, directory / "samples.csv", seconds, label)
    end = utc_now()
    timestamps = []
    counts = dict.fromkeys(ROOMS, 0)
    with (directory / "samples.csv").open(encoding="utf-8", newline="") as samples:
        for row in csv.DictReader(samples):
            timestamps.append(row["timestamp"])
            counts[row["room"]] += row["temperature_valid"] == row["humidity_valid"] == "1"
    if timestamps:
        start = min(start, min(timestamps))
        end = max(end, (datetime.fromisoformat(max(timestamps)) + timedelta(microseconds=1)).isoformat())
    record = {"experiment": experiment.name, "session": label, "provenance": "hardware",
              "window_utc": [start, end], "samples": counts, "rows": count}
    (directory / "session.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record))
    return all(counts.values())


def capture(database, output, seconds, session):
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        last = db.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0]
        with output.open("x", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(("timestamp", "session", "room", "mode", *FIELDS,
                             *(f"{field}_valid" for field in FIELDS)))
            count = 0
            end = monotonic() + seconds
            while True:
                entries = db.execute(
                    "SELECT id, timestamp, room, data FROM events WHERE id > ? AND kind = 'telemetry' ORDER BY id",
                    (last,),
                ).fetchall()
                for last, timestamp, room, payload in entries:
                    values = json.loads(payload)
                    if values.get("mode") != "hardware" or room not in ROOMS:
                        continue
                    row = tuple(values.get(field) for field in FIELDS)
                    writer.writerow((timestamp, session, room, "hardware", *row,
                                     *(int(value is not None) for value in row)))
                    count += 1
                file.flush()
                remaining = end - monotonic()
                if remaining <= 0:
                    return count
                sleep(min(1, remaining))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "gateway/data/events.sqlite3")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--session", help="Nonprivate trial label")
    parser.add_argument("--seconds", type=int, default=300)
    parser.add_argument("--experiments", type=Path, default=ROOT / "lab-evidence/environment")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--new-experiment", action="store_true")
    modes.add_argument("--experiment", type=Path)
    modes.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    try:
        if args.new_experiment:
            name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
            directory = args.experiments / name
            directory.mkdir(parents=True)
            print(directory.resolve())
            return 0
        if args.summary:
            print(json.dumps(summarize(args.database, args.experiments), indent=2))
            return 0
        if args.seconds < 3 or not args.session or not args.session.strip():
            parser.error("Capture at least three seconds under a named trial")
        if args.experiment:
            if args.session not in SESSIONS:
                parser.error("Select normal_training, normal_test or anomaly_test")
            return 0 if capture_session(args.database, args.experiment, args.session, args.seconds) else 2
        if not args.output:
            parser.error("Choose --experiment or --output")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        count = capture(args.database, args.output, args.seconds, args.session)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.error(str(exc))
    print(f"Captured {count} physical telemetry rows in {args.output}")
    return 0 if count else 2


if __name__ == "__main__":
    raise SystemExit(main())
