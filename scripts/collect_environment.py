"""Export new hardware telemetry from the running gateway's SQLite event log."""

import argparse
import csv
import json
from pathlib import Path
import sqlite3
from time import monotonic, sleep

from check_hardware import ROOT

FIELDS = ("temperature", "humidity", "motion", "light")
ROOMS = ("living_room", "bedroom")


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
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--session", required=True, help="Nonprivate trial label")
    parser.add_argument("--seconds", type=int, default=300)
    args = parser.parse_args()
    if args.seconds < 3 or not args.session.strip():
        parser.error("Capture at least three seconds under a named trial")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        count = capture(args.database, args.output, args.seconds, args.session)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.error(str(exc))
    print(f"Captured {count} physical telemetry rows in {args.output}")
    return 0 if count else 2


if __name__ == "__main__":
    raise SystemExit(main())
