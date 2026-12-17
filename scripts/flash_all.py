"""Build the three Yolo UNO roles, verify each selected board, then flash it."""

import argparse
import json
import re
import subprocess
from time import monotonic, sleep

from check_hardware import enumerate_ports, inspect
from setup_hardware import (
    DEPLOYMENT, FIRMWARE, NATIVE_VID, PRIVATE, ROLES, atomically_write, firmware_python,
    rom_probe, save_coordinator_port, select_board,
)

TARGETS = {"coordinator": "coordinator_yolouno", "node_living_room": "node_living_room",
           "node_bedroom": "node_bedroom"}


def pio(*args):
    subprocess.run([firmware_python(), "-m", "platformio", "run", "-d", str(FIRMWARE), *args], check=True)


def verify_assignment(expected, detected):
    if expected["station_mac"] != detected["station_mac"]:
        raise ValueError("Wrong board for this role. Compare the label and reconnect the assigned board.")
    if expected["flash_bytes"] != detected["flash_bytes"]:
        raise ValueError("Flash capacity changed since provisioning. Verify the board before uploading.")


def verify_deployment_channel(deployment, private_header):
    channel = deployment.get("channel")
    definitions = re.findall(r"(?m)^[ \t]*#define[ \t]+SH_CHANNEL[ \t]+([^\r\n]+)", private_header)
    if (type(channel) is not int or not 1 <= channel <= 11 or len(definitions) != 1
            or not re.fullmatch(rf"{channel}[ \t]*(?://.*)?", definitions[0])):
        raise ValueError("The saved deployment and private header must specify the same ESP-NOW channel (1–11)")


def await_firmware(port, role, mac, version):
    deadline = monotonic() + 25
    while monotonic() < deadline:
        ports = [entry["port"] for entry in enumerate_ports()
                 if entry["vid"] == NATIVE_VID and not entry["bluetooth"]]
        ports.sort(key=lambda candidate: candidate.casefold() != port.casefold())
        for candidate in ports:
            data = inspect(candidate, 115200, 2).get("diagnostic", {})
            if data.get("station_mac") != mac:
                continue
            if data.get("role") != role or data.get("firmware") != version or data.get("native_usb_cdc") is not True:
                raise ValueError(f"{candidate} booted with an unexpected firmware role or version")
            return candidate, data["encrypted_peers"]
        sleep(0.25)
    raise ValueError("No matching post-flash diagnostic. Press RESET normally, rescan the COM port and retry the role.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=ROLES, help="Reflash a single assigned role")
    parser.add_argument("--version", default="3.0.0", help="Expected version reported after USB upload")
    args = parser.parse_args()
    try:
        config = json.loads(DEPLOYMENT.read_text(encoding="utf-8"))
        private = PRIVATE.read_text(encoding="utf-8")
        verify_deployment_channel(config, private)
        for tag, role in zip(("COORDINATOR", "LIVING", "BEDROOM"), ROLES):
            mac = config["boards"][role]["station_mac"]
            if f'#define SH_{tag}_MAC "{mac}"' not in private.splitlines():
                raise ValueError(f"The deployment and private header disagree for {role}")

        roles = (args.role,) if args.role else ROLES
        targets = [TARGETS[role] for role in roles]
        if not args.role:
            targets.append("coordinator_yolouno_ota_next")
        pio(*(item for target in targets for item in ("-e", target)))
        for role in roles:
            port = select_board(role)
            expected = config["boards"][role]
            if input(f"Type FLASH to verify the board and upload {TARGETS[role]} to {port}: ") != "FLASH":
                raise ValueError("Upload cancelled before flashing the selected board")
            verify_assignment(expected, rom_probe(port, leave_in_loader=True))
            pio("-e", TARGETS[role], "-t", "upload", "--upload-port", port)
            detected_port, encrypted = await_firmware(port, role, expected["station_mac"], args.version)
            if not encrypted:
                raise ValueError(f"{role} booted but could not configure its encrypted peer entries")
            expected["port"] = detected_port
            atomically_write(DEPLOYMENT, json.dumps(config, indent=2) + "\n")
            if role == "coordinator":
                save_coordinator_port(detected_port)
            print(f"{role} {args.version} {expected['station_mac']} on {detected_port}: encrypted peers configured")
        print("Power both room nodes. Run check_hardware.py with the coordinator COM port for registration.")
    except FileNotFoundError:
        parser.error("Private deployment is missing. Run python scripts/setup_hardware.py first.")
    except (EOFError, KeyError, OSError, subprocess.SubprocessError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
