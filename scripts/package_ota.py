"""Generate a CoreIOT upload manifest for an ESP32 coordinator binary."""

import argparse
import hashlib
import json
from pathlib import Path
import re

TARGETS = {
    "esp32s3": (0x0009, "smart-home-coordinator-yolouno", 0x1E0000, 4),
    "esp32": (0x0000, "smart-home-coordinator", 0x140000, 4),
}


def package(binary, version, chip="esp32"):
    if not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){2}", version) or not any(
        int(part) for part in version.split(".")
    ):
        raise ValueError("Use a nonzero three-part numeric release version")
    chip_id, title, slot_bytes, flash_mib = TARGETS[chip]
    contents = binary.read_bytes()
    if len(contents) < 36 or contents[0] != 0xE9 or len(contents) > slot_bytes:
        raise ValueError("Expected an ESP32 application image within the coordinator OTA slot")
    if contents[32:36] != bytes.fromhex("3254cdab"):
        raise ValueError("Expected an ESP-IDF application descriptor")
    if int.from_bytes(contents[12:14], "little") != chip_id:
        raise ValueError(f"Firmware image is not built for {chip}")
    if (1 << (contents[3] >> 4)) != flash_mib:
        raise ValueError("Firmware flash layout does not match the configured coordinator layout")
    marker = f"{title}@{version}".encode("ascii") + b"\x00"
    if marker not in contents:
        raise ValueError("The expected release version and title are absent from the coordinator image")
    return {
        "title": title, "version": version, "type": "FIRMWARE", "chip": chip,
        "flash_layout_bytes": flash_mib * 1048576, "file": binary.name, "fw_size": len(contents),
        "fw_checksum_algorithm": "SHA256", "fw_checksum": hashlib.sha256(contents).hexdigest(),
        "coordinator_default_slot_bytes": slot_bytes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("version")
    parser.add_argument("--chip", choices=TARGETS, default="esp32s3")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = package(args.image, args.version, args.chip)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Manifest written to {args.output}")


if __name__ == "__main__":
    main()
