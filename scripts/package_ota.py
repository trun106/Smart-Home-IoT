"""Generate a CoreIOT upload manifest for an ESP32 coordinator binary."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]

TARGETS = {
    "esp32s3": (0x0009, "smart-home-coordinator-yolouno", 0x1E0000, 4),
    "esp32": (0x0000, "smart-home-coordinator", 0x140000, 4),
}
BUILDS = {
    ("esp32s3", "3.0.0"): "coordinator_yolouno",
    ("esp32s3", "3.0.1"): "coordinator_yolouno_ota_next",
    ("esp32", "3.0.0"): "coordinator_wroom",
    ("esp32", "3.0.1"): "coordinator_ota_next",
}


def source_commit():
    source = ROOT / "SOURCE_COMMIT.txt"
    if source.is_file():
        return source.read_text(encoding="ascii").strip()
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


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
    parser.add_argument("--source-commit", help="Full source commit if built outside this checkout")
    parser.add_argument("--build-target", help="Build environment if image was copied before packaging")
    args = parser.parse_args()
    try:
        result = package(args.image, args.version, args.chip)
        target = args.build_target or args.image.parent.name
        expected = BUILDS.get((args.chip, args.version))
        if expected and target != expected:
            raise ValueError(f"Expected build target {expected}; use --build-target for a copied image")
        commit = args.source_commit or source_commit()
        if not commit or not re.fullmatch(r"[a-f0-9]{40}", commit):
            raise ValueError("A valid full source commit is required")
        result.update(build_target=target, source_commit=commit)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Manifest written to {args.output}")


if __name__ == "__main__":
    main()
