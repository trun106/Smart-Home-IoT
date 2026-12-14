"""Start an isolated gateway and collect machine-readable lab preflight evidence."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep

import httpx

from check_hardware import ROOT, preflight, settings


def check_api(mode, port, config, report):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        api_port = listener.getsockname()[1]
    args = [sys.executable, str(ROOT / "scripts/start_gateway.py"),
            "simulator" if mode == "simulator" else "hardware", "--port", str(api_port)]
    if port:
        args += ["--serial-port", port]
    env = dict(os.environ)
    if mode == "simulator":
        env.update(COREIOT_TOKEN="", COREIOT_ALLOW_SIMULATION="false", LLM_BASE_URL="", EVENT_DB=":memory:")
    elif mode == "hardware":
        env["COREIOT_TOKEN"] = ""
    headers = {}
    if token := (config.get("GATEWAY_OPERATOR_TOKEN") or config.get("GATEWAY_ADMIN_TOKEN")):
        headers["Authorization"] = f"Bearer {token}"
    with subprocess.Popen(args, cwd=ROOT, env=env) as gateway, httpx.Client(
        base_url=f"http://127.0.0.1:{api_port}", headers=headers, timeout=2, trust_env=False,
    ) as client:
        try:
            deadline = monotonic() + (12 if mode == "simulator" else 40)
            while monotonic() < deadline and gateway.poll() is None:
                try:
                    result = client.get("/health")
                    result.raise_for_status()
                    health = result.json()
                    report["health"] = health
                    if health["mock_serial"] != (mode == "simulator"):
                        raise RuntimeError("Gateway reported the wrong transport mode")
                    if mode != "simulator" and not health["coordinator"]:
                        sleep(0.5)
                        continue
                    rooms = client.get("/api/rooms")
                    rooms.raise_for_status()
                    report["room_online"] = {room: value["online"] for room, value in rooms.json().items()}
                    if mode != "simulator" and not all(
                        report["room_online"].get(room) for room in ("living_room", "bedroom")
                    ):
                        sleep(0.5)
                        continue
                    if mode == "live-coreiot" and (
                        not health["coreiot_connected"] or health.get("coreiot_children_online") != 2
                    ):
                        sleep(0.5)
                        continue
                    report["passed"] = True
                    return
                except httpx.RequestError:
                    sleep(0.25)
            report["failure"] = "Gateway startup, both rooms or live CoreIOT registration did not become ready"
        finally:
            if gateway.poll() is None:
                gateway.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("simulator", "hardware", "live-coreiot"), required=True)
    parser.add_argument("--port", help="Explicit coordinator COM port (or use SERIAL_PORT)")
    parser.add_argument("--output", type=Path, default=ROOT / "lab-evidence" / "verification.json")
    args = parser.parse_args()
    config = settings()
    port = (args.port or config.get("SERIAL_PORT")) if args.mode != "simulator" else None
    report = {"utc": datetime.now(timezone.utc).isoformat(), "mode": args.mode, "passed": False,
              "preflight": preflight(port)}
    try:
        if args.mode != "simulator" and not port:
            report["failure"] = "Identify a coordinator port and pass --port or set SERIAL_PORT"
        elif args.mode != "simulator" and not all(
            report["preflight"]["serial"].get(field) for field in ("protocol_ok", "both_nodes_online")
        ):
            report["failure"] = "The selected serial port did not show a version-1 coordinator and both peers"
        elif args.mode == "live-coreiot" and not config.get("COREIOT_TOKEN"):
            report["failure"] = "Set COREIOT_TOKEN before live verification"
        elif args.mode == "live-coreiot" and (config.get("COREIOT_TLS") or "true").lower() != "true":
            report["failure"] = "Set COREIOT_TLS=true before live verification"
        else:
            check_api(args.mode, port, config, report)
    except (httpx.HTTPError, RuntimeError, OSError, ValueError) as exc:
        # Keep credential-bearing URLs and settings out of evidence.
        report["failure"] = f"Verification stopped ({type(exc).__name__})"
    finally:
        report["manual_evidence"] = ["Observe each actuator and correlate the command ID",
                                      "Save CoreIOT widget, RuleChain and notification captures",
                                      "Record OTA reboot and bilingual microphone-to-speaker trials"]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Evidence written to {args.output}")
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
