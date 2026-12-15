"""Store passive and operator-observed acceptance records in separate lab runs."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "lab-evidence"
MODES = ("simulator", "hardware", "live-coreiot", "cloud-llm", "xiaozhi-desktop")
STATUSES = ("PASS", "FAIL", "SKIPPED", "BLOCKED")
TESTS = {
    "USB01": (1, "T08", "Coordinator version-1 USB heartbeat and gateway handshake"),
    "NODE01": (2, "T06/T08", "Both rooms online with fresh configured sensors"),
    "LOAD01": (3, "T06/T08", "Each LED, fan and RGB output visibly follows its correlated application ACK"),
    "LOAD02": (3, "T08", "Offline target and missing ACK are reported as failures"),
    "WEB01": (4, "T07/T10", "Local dashboard and coordinator embedded web display fresh room state"),
    "WEB02": (4, "T07/T10", "Authorized local and embedded controls match visibly observed output"),
    "CLOUD01": (5, "T08", "TLS gateway session and both MQTT child registrations"),
    "CLOUD02": (5, "T08/T11", "Tenant charts display room telemetry and client attributes"),
    "CLOUD03": (5, "T11", "Two-way RPC response, command ID, widget state and observed output agree"),
    "CLOUD04": (5, "T08/T11", "Unplug and reconnect resynchronize child activity, telemetry and output"),
    "RULE01": (6, "T12/T15", "Threshold alarm creates once, clears at recovery threshold and can recur"),
    "RULE02": (6, "T12", "Opted-in cloud automation uses a two-way RPC with application confirmation"),
    "RULE03": (6, "T13", "Notification arrives once per new alarm in approved destination"),
    "RULE04": (6, "T12/T15", "Missing telemetry raises offline alarm, fresh telemetry clears it"),
    "RULE05": (6, "T12", "Calibrated living-room raw ADC raises and clears a low-light alarm"),
    "LLM01": (7, "N01", "Chosen provider passes JSON and tool calls with separate model timing"),
    "LLM02": (7, "N01", "Equivalent labeled baseline, cloud-only and hybrid runs; safe disconnect"),
    "VOICE01": (8, "N02", "Paired desktop understands Vietnamese, invokes correct tool and speaks its result"),
    "VOICE02": (8, "N02", "Vietnamese voice reports offline or missing ACK without claiming execution"),
    "OTA01": (9, "T14", "HTTPS OTA 3.0.0 to 3.0.1 succeeds after two fresh room heartbeats"),
    "OTA02": (9, "T14", "Invalid checksum and interrupted transfer keep 3.0.0; retry and downgrade policies verified"),
    "AI01": (10, "T09", "Versioned measured local training data, held-out evaluation and model provenance"),
    "AI02": (10, "T09", "Measured local gateway model events on real sensor input, with dashboard and CoreIOT publication"),
    "PERF01": (10, "T06/T08/T09", "Separate measured transport ACK, inference and application timings"),
}
PASSIVE = {"USB01", "NODE01", "CLOUD01"}
STAGE_MODES = {
    5: {"live-coreiot"}, 6: {"live-coreiot"}, 7: {"cloud-llm"}, 8: {"xiaozhi-desktop"},
}
HARDWARE_MODES = {"hardware", "live-coreiot"}
SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
# Reject obvious private material. The operator must review attachments separately.
PRIVATE = re.compile(r"(?i)(bearer\s+|(?:api[_ -]?key|password|token|secret)\s*[:=]|https?://|[\w.+-]+@[\w.-]+\.[a-z]{2,})")


def now():
    return datetime.now(timezone.utc)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as file:
        file.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def open_run(mode, firmware=None, root=EVIDENCE):
    ident = f'{now():%Y%m%dT%H%M%S%fZ}-{uuid4().hex[:8]}'
    run = root / ident
    run.mkdir(parents=True)
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    tree = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                          cwd=ROOT, capture_output=True, text=True)
    config = {"run_id": ident, "mode": mode, "git_commit": git.stdout.strip() or None,
              "tracked_tree_dirty": bool(tree.stdout) if tree.returncode == 0 else None,
              "firmware_version": firmware, "timestamp": now().isoformat()}
    write_json(run / "run.json", config)
    return run


def record(run, test, status, observed, *, evidence=None, command_id=None, operator=False, firmware=None):
    stage, criterion, expected = TESTS[test]
    if (status == "PASS" and test not in PASSIVE and not operator):
        raise ValueError("Functional PASS requires explicit supervised operator confirmation")
    if status == "PASS" and not evidence:
        raise ValueError("PASS requires an evidence filename in the run directory")
    if evidence and (Path(evidence).name != evidence or PRIVATE.search(evidence)
                     or not (run / evidence).resolve().is_relative_to(run.resolve())
                     or not (run / evidence).is_file()):
        raise ValueError("Evidence must name a reviewed file directly in the run directory")
    if PRIVATE.search(observed) or len(observed) > 2000:
        raise ValueError("Use a brief observation with no credentials, URLs or private account details")
    for value in (command_id, firmware):
        if value and not re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}", value):
            raise ValueError("Invalid command ID or firmware version")
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    entry = {**meta, "timestamp": now().isoformat(), "stage": stage, "test_id": test,
             "criterion": criterion, "expected": expected, "observed": observed, "status": status,
             "command_id": command_id, "evidence_filename": evidence,
             "verification": "supervised" if operator else "passive",
             "firmware_version": firmware or meta["firmware_version"]}
    write_json(run / f"record-{test}-{uuid4().hex[:12]}.json", entry)


def summarize(root):
    latest = {}
    history = []
    for path in root.glob("*/record-*.json"):
        entry = json.loads(path.read_text(encoding="utf-8"))
        history.append(entry)
    for entry in sorted(history, key=lambda entry: (entry["timestamp"], entry["run_id"])):
        latest[entry["test_id"], entry["mode"]] = entry
    return {"runs": len(list(root.glob("*/run.json"))), "records": len(history),
            "latest_by_test_and_mode": sorted(latest.values(), key=lambda entry: (
                entry["stage"], entry["test_id"], entry["mode"])),
            "pending_deployment": [test for test in TESTS if not any(
                entry["test_id"] == test and entry["status"] == "PASS"
                and entry["mode"] in STAGE_MODES.get(entry["stage"], HARDWARE_MODES)
                for entry in latest.values()
            )]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    new = sub.add_parser("new")
    new.add_argument("--mode", required=True, choices=MODES)
    add = sub.add_parser("record")
    add.add_argument("--run", required=True)
    add.add_argument("--test", required=True, choices=TESTS)
    add.add_argument("--status", required=True, choices=STATUSES)
    add.add_argument("--observed", required=True)
    add.add_argument("--evidence")
    add.add_argument("--command-id")
    add.add_argument("--firmware")
    add.add_argument("--operator-confirmed", action="store_true",
                     help="Attest that the trial was supervised and any evidence was reviewed for private data")
    summary = sub.add_parser("summarize")
    summary.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "new":
            print(open_run(args.mode))
        elif args.action == "record":
            if not SAFE_ID.fullmatch(args.run):
                raise ValueError("Use the run ID, without a path")
            record(EVIDENCE / args.run, args.test, args.status, args.observed, evidence=args.evidence,
                   command_id=args.command_id, operator=args.operator_confirmed, firmware=args.firmware)
        else:
            report = summarize(EVIDENCE)
            if args.output:
                write_json(args.output, report)
            else:
                print(json.dumps(report, ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
