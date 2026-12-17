"""Identify three Yolo UNO boards and create private lab configuration."""

import argparse
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys

from check_hardware import ROOT, enumerate_ports, settings

FIRMWARE = ROOT / "firmware"
DEPLOYMENT = FIRMWARE / "deployment.local.json"
PRIVATE = FIRMWARE / "common" / "config.local.h"
ROLES = ("coordinator", "node_living_room", "node_bedroom")
NATIVE_VID = "303A"
FLASH_MIN_BYTES = 4 * 1024 * 1024
MAC_RE = re.compile(r"[0-9A-F]{2}(?::[0-9A-F]{2}){5}")


def firmware_python():
    executable = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    installed = FIRMWARE / ".venv" / executable
    return str(installed) if installed.is_file() else sys.executable


def atomically_write(path, content):
    staging = path.with_name(path.name + ".tmp")
    staging.write_text(content, encoding="utf-8")
    staging.replace(path)


def select_board(role):
    input(f"Connect only {role} with a data USB cable and press Enter. Label the board before continuing. ")
    candidates = [entry for entry in enumerate_ports() if not entry["bluetooth"] and entry["vid"] == NATIVE_VID]
    if not candidates:
        raise ValueError("No Espressif native USB device found. Check the cable, enter BOOT/RESET and try again.")
    for entry in candidates:
        print(f'{entry["port"]}  {entry["vid"]}:{entry["pid"]}  {entry["description"]}')
    answer = input(f'Type the port for {role} [{candidates[0]["port"]}]: ').strip() or candidates[0]["port"]
    for entry in candidates:
        if entry["port"].casefold() == answer.casefold():
            return entry["port"]
    raise ValueError("Select a listed Espressif USB port. Bluetooth and unrelated serial devices are ineligible.")


def parse_rom_report(report):
    chip = re.search(r"(?im)^Chip is (ESP32-S3[^\r\n]*)", report)
    mac = re.search(r"(?im)^MAC:\s*([\da-f:]{17})\s*$", report)
    flash = re.search(r"(?im)^Detected flash size:\s*(\d+)\s*MB", report)
    if not (chip and mac and flash):
        raise ValueError("Could not verify an ESP32-S3 chip, station MAC and flash capacity through the ROM")
    address = mac[1].upper()
    capacity = int(flash[1]) * 1024 * 1024
    if not MAC_RE.fullmatch(address) or address == "00:00:00:00:00:00" or int(address[:2], 16) & 1:
        raise ValueError("The chip returned an invalid unicast station MAC")
    if capacity < FLASH_MIN_BYTES:
        raise ValueError("This partition layout requires at least 4 MB of physical flash")
    psram = re.search(r"(?im)^Features:.*?(Embedded PSRAM[^,\r\n]*)", report)
    return {"station_mac": address, "chip": chip[1], "flash_bytes": capacity,
            "psram_reported": psram[1] if psram else None}


def rom_probe(port, leave_in_loader=False):
    args = [firmware_python(), "-m", "esptool", "--chip", "esp32s3", "--port", port,
            "--after", "no_reset" if leave_in_loader else "hard_reset", "flash_id"]
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=45)
    if result.returncode:
        hint = result.stderr.strip().splitlines()[-1:] or result.stdout.strip().splitlines()[-1:]
        raise ValueError(f"ROM probe failed on {port}. Hold BOOT, press and release RESET, release BOOT, then recheck the port. {' '.join(hint)}")
    return {"port": port, **parse_rom_report(result.stdout)}


def private_header(boards, channel, white, single_input, status_pixel, active_low_led):
    lines = ["#pragma once", "", "// Generated private deployment settings."]
    for tag, role in zip(("COORDINATOR", "LIVING", "BEDROOM"), ROLES):
        lines.append(f'#define SH_{tag}_MAC "{boards[role]["station_mac"]}"')
    for name in ("PRIMARY", "LIVING", "BEDROOM"):
        key = "".join(f"\\x{byte:02x}" for byte in secrets.token_bytes(16))
        lines.append(f'#define SH_{name}_KEY "{key}"')
    lines.extend([
        f"#define SH_CHANNEL {channel}",
        f'#define SH_AP_PASSWORD "{secrets.token_urlsafe(18)}"',
        f'#define SH_WEB_PASSWORD "{secrets.token_urlsafe(18)}"',
        f"#define SH_LIVING_LED_NEOPIXEL {int(white)}",
        f"#define SH_LIVING_LED_ACTIVE_HIGH {int(not active_low_led)}",
        f"#define SH_LIVING_FAN_SINGLE_INPUT {int(single_input)}",
        f"#define SH_BEDROOM_FAN_SINGLE_INPUT {int(single_input)}",
        f"#define SH_COORDINATOR_STATUS_PIXEL {int(status_pixel)}",
    ])
    return "\n".join(lines) + "\n"


def save_coordinator_port(port):
    path = ROOT / "gateway/.env"
    original = path.read_text(encoding="utf-8") if path.exists() else ""
    changes = {"SERIAL_PORT": port}
    config = settings()
    if not any(config.get(f"GATEWAY_{role}_TOKEN") for role in ("ADMIN", "OPERATOR")):
        changes["GATEWAY_OPERATOR_TOKEN"] = secrets.token_urlsafe(32)
    for name, value in changes.items():
        assignment = f"{name}={value}"
        pattern = rf"(?m)^[ \t]*{name}=[^\r\n]*"
        if re.search(pattern, original):
            original = re.sub(pattern, assignment, original)
        else:
            original = original.rstrip("\n") + "\n" + assignment + "\n"
    atomically_write(path, original.lstrip("\n"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", type=int, choices=range(1, 12), default=6)
    parser.add_argument("--living-led", choices=("digital", "neopixel"), default="digital")
    parser.add_argument("--active-low-led", action="store_true", help="Use an active-low digital LED module")
    parser.add_argument("--single-input-fans", action="store_true", help="Use separate active-high drivers on S1 only")
    parser.add_argument("--status-pixel", action="store_true", help="Enable coordinator onboard GPIO48 indicator")
    args = parser.parse_args()
    if args.active_low_led and args.living_led != "digital":
        parser.error("--active-low-led requires a digital module")
    if (DEPLOYMENT.exists() or PRIVATE.exists()) and input(
        "This replaces private radio keys and requires reflashing all three boards. Type REKEY to continue: "
    ) != "REKEY":
        parser.exit(1, "Configuration was kept. Use flash_all.py to reuse it.\n")
    try:
        boards = {}
        for role in ROLES:
            device = rom_probe(select_board(role))
            if device["station_mac"] in {board["station_mac"] for board in boards.values()}:
                raise ValueError("This station MAC is already assigned to another board")
            boards[role] = device
            print(f'{role}  {device["station_mac"]}  {device["flash_bytes"] // (1024 * 1024)} MB  {device["chip"]}')
        atomically_write(PRIVATE, private_header(boards, args.channel, args.living_led == "neopixel",
                                                args.single_input_fans, args.status_pixel, args.active_low_led))
        atomically_write(DEPLOYMENT, json.dumps({"channel": args.channel, "boards": boards}, indent=2) + "\n")
        print("Saved private firmware configuration and role assignments. Run python scripts/flash_all.py.")
    except (EOFError, OSError, subprocess.TimeoutExpired, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
