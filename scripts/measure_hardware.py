"""Summarize recorded hardware command outcomes without issuing new commands."""

import argparse
import csv
import json
from math import ceil, isfinite
from pathlib import Path
import sqlite3
from statistics import fmean, median
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "gateway/data/events.sqlite3")
    parser.add_argument("--since", required=True, help="UTC ISO start of the selected trial window")
    parser.add_argument("--until", required=True, help="UTC ISO end of the selected trial window")
    parser.add_argument("--output", type=Path, required=True, help="New CSV output path")
    args = parser.parse_args()
    if args.since >= args.until or args.output.suffix != ".csv":
        parser.error("Provide an ordered UTC window and a .csv output path")
    rows = []
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as database:
        for utc, room, payload in database.execute(
            "SELECT timestamp,room,data FROM events WHERE kind='command' AND timestamp>=? AND timestamp<? ORDER BY id",
            (args.since, args.until),
        ):
            event = json.loads(payload)
            duration = event.get("duration_ms")
            if (event.get("mode") != "hardware" or event.get("status") in {"pending", "dispatched"}
                    or type(duration) not in (int, float) or not isfinite(duration)):
                continue
            rows.append((utc, room, event.get("device"), event.get("action"), event.get("status"), duration))
    if not rows:
        parser.error("No terminal hardware command timings in the selected window")
    samples = sorted(row[-1] for row in rows if row[-2] == "acknowledged")
    with args.output.open("x", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(("timestamp_utc", "room", "device", "action", "status", "gateway_service_ms"))
        writer.writerows(rows)
    report = {
        "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "environment": "Windows gateway hardware-mode SQLite events",
        "boundary": "gateway command service start to firmware ACK or terminal outcome",
        "window": [args.since, args.until], "trials": len(rows),
        "success": len(samples), "failure": len(rows) - len(samples),
        "ack_latency_ms": (dict(min=samples[0], max=samples[-1], mean=fmean(samples), median=median(samples),
                                p95=samples[ceil(len(samples) * 0.95) - 1]) if samples else None),
    }
    with args.output.with_suffix(".json").open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
        output.write("\n")


if __name__ == "__main__":
    main()
