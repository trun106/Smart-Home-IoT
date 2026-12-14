"""Generate a CoreIOT upload manifest for an ESP32 coordinator binary."""

import argparse
import hashlib
import json
from pathlib import Path
import re

APP_SLOT_BYTES = 0x140000


def package(binary, version):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}", version):
        raise ValueError("Use a three-part release version")
    contents = binary.read_bytes()
    if len(contents) < 24 or contents[0] != 0xE9 or len(contents) > APP_SLOT_BYTES:
        raise ValueError("Expected an ESP32 application image within the default coordinator slot")
    if version.encode("ascii") + b"\0" not in contents:
        raise ValueError("The expected release version is absent from the application image")
    return {
        "title": "smart-home-coordinator", "version": version, "type": "FIRMWARE",
        "file": binary.name, "fw_size": len(contents), "fw_checksum_algorithm": "SHA256",
        "fw_checksum": hashlib.sha256(contents).hexdigest(), "coordinator_default_slot_bytes": APP_SLOT_BYTES,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("version")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = package(args.image, args.version)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Manifest written to {args.output}")


if __name__ == "__main__":
    main()
