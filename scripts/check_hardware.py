"""Enumerate USB ports and passively inspect the selected coordinator."""

import argparse
import json
import os
from pathlib import Path
from time import monotonic

import serial
from dotenv import dotenv_values
from serial.tools import list_ports

ROOT = Path(__file__).resolve().parents[1]
USB_VENDORS = {0x303A: "Espressif", 0x10C4: "Silicon Labs", 0x1A86: "WCH", 0x0403: "FTDI"}


def settings():
    return {**dotenv_values(ROOT / "gateway" / ".env"), **os.environ}


def enumerate_ports():
    return [
        {"port": port.device, "description": port.description,
         "vid": f"{port.vid:04X}" if port.vid is not None else None,
         "pid": f"{port.pid:04X}" if port.pid is not None else None,
         "likely_interface": USB_VENDORS.get(port.vid),
         "bluetooth": "BTHENUM" in port.hwid.upper() or "bluetooth" in port.description.casefold()}
        for port in list_ports.comports()
    ]


def inspect(port, baud, duration):
    result = {"port": port, "baudrate": baud, "opened": False, "coordinator": None, "rooms": {},
              "observed_protocols": [], "malformed_lines": 0}
    serial_link = serial.Serial(port=None, baudrate=baud, timeout=0.15)
    serial_link.port = port
    serial_link.dtr = False
    serial_link.rts = False
    try:
        with serial_link:
            result["opened"] = True
            deadline = monotonic() + duration
            last_seen = {}
            while monotonic() < deadline:
                line = serial_link.read_until(size=4096)
                if not line or not line.startswith(b"{"):
                    continue
                try:
                    msg = json.loads(line)
                    if not isinstance(msg, dict):
                        raise ValueError("Non-object serial message")
                except (ValueError, UnicodeError):
                    result["malformed_lines"] += 1
                    continue
                if msg.get("type") == "diagnostic" and msg.get("v") == 1:
                    result["diagnostic"] = {key: msg[key] for key in (
                        "role", "firmware", "station_mac", "chip", "chip_revision", "flash_bytes",
                        "psram_bytes_available", "native_usb_cdc", "encrypted_peers",
                    ) if key in msg}
                    continue
                version = msg.get("v")
                if type(version) is int and version not in result["observed_protocols"]:
                    result["observed_protocols"].append(version)
                if version != 1:
                    continue
                if msg.get("node_id") == "coordinator" and msg.get("type") == "heartbeat":
                    result["coordinator"] = {key: msg[key] for key in (
                        "v", "firmware", "boot", "channel", "ota_configured", "ota_state",
                        "ota_target", "ota_progress", "ota_error", "ota_rooms",
                    ) if key in msg}
                node = msg.get("node_id")
                kind = msg.get("type")
                if not isinstance(node, str) or node == "coordinator" or kind not in {
                    "registration", "heartbeat", "telemetry", "offline"
                }:
                    continue
                entry = result["rooms"].setdefault(node, {"room": msg.get("room"), "capabilities": {},
                                                           "sensors": [], "heartbeat_observed": False})
                entry["online"] = kind != "offline"
                entry["heartbeat_observed"] |= kind == "heartbeat"
                if entry["online"]:
                    last_seen[node] = monotonic()
                    if isinstance(msg.get("devices"), dict):
                        entry["capabilities"] = {key: "firmware output" for key in msg["devices"]}
                    entry["sensors"] = sorted(key for key in (
                        "temperature", "humidity", "motion", "light", "ml_class", "ml_inference_us"
                    ) if key in msg)
                    entry["firmware"] = msg.get("firmware")
            for node, entry in result["rooms"].items():
                seconds = round(monotonic() - last_seen[node], 1) if node in last_seen else None
                entry["last_frame_age_s"] = seconds
                entry["online"] = bool(entry["online"] and seconds is not None and seconds <= 12)
    except (OSError, serial.SerialException, ValueError) as exc:
        result["error"] = f"Unable to open or monitor the selected port ({type(exc).__name__})"
    result["protocol_ok"] = bool(result["coordinator"] and result["coordinator"]["v"] == 1)
    result["both_nodes_online"] = all(result["rooms"].get(node, {}).get("online")
                                      for node in ("node_living_room", "node_bedroom"))
    return result


def preflight(port=None, baud=None, seconds=10):
    config = settings()
    ports = enumerate_ports()
    report = {"ports": ports, "gateway_config": {
        "port_configured": bool(config.get("SERIAL_PORT")),
        "operator_or_admin_configured": any(len(config.get(var) or "") >= 24 for var in
                                            ("GATEWAY_OPERATOR_TOKEN", "GATEWAY_ADMIN_TOKEN")),
        "coreiot_token_configured": bool(config.get("COREIOT_TOKEN")),
        "llm_configured": bool(config.get("LLM_BASE_URL") and config.get("LLM_MODEL")),
    }}
    if port:
        if any(entry["port"].casefold() == port.casefold() and entry["bluetooth"] for entry in ports):
            report["serial"] = {"protocol_ok": False, "both_nodes_online": False,
                                "error": "The selected port is identified as Bluetooth"}
        else:
            report["serial"] = inspect(port, baud or int(config.get("SERIAL_BAUDRATE") or 115200), seconds)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="Confirmed coordinator COM port. Omit to list interfaces without opening them.")
    parser.add_argument("--baud", type=int)
    parser.add_argument("--seconds", type=int, choices=range(5, 61), default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = preflight(args.port, args.baud, args.seconds)
    payload = json.dumps(report, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    if args.port and not (report["serial"]["protocol_ok"] and report["serial"]["both_nodes_online"]):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
