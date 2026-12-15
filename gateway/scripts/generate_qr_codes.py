"""Generate printable QR code PNGs for YoloUNO hardware node auto-provisioning."""

from __future__ import annotations

import json
from pathlib import Path

import qrcode
from qrcode.image.pure import PyPNGImage

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
QR_OUT_DIR = ROOT_DIR / "docs" / "qr_codes"

SAMPLE_NODES = [
    {
        "filename": "node_kitchen.png",
        "payload": {
            "node_id": "node_kitchen",
            "mac_address": "A0:B1:C2:D3:E4:01",
            "room": "kitchen",
            "name": "Kitchen",
            "sensors": ["temperature", "humidity", "motion"],
            "devices": {"fan": False, "led": False},
        },
    },
    {
        "filename": "node_office.png",
        "payload": {
            "node_id": "node_office",
            "mac_address": "A0:B1:C2:D3:E4:02",
            "room": "office",
            "name": "Study Office",
            "sensors": ["temperature", "humidity", "motion", "light"],
            "devices": {"fan": False, "rgb_led": {"type": "rgb_light"}},
        },
    },
]


def main() -> None:
    QR_OUT_DIR.mkdir(parents=True, exist_ok=True)
    for item in SAMPLE_NODES:
        img = qrcode.make(json.dumps(item["payload"], separators=(",", ":")), image_factory=PyPNGImage)
        out_path = QR_OUT_DIR / item["filename"]
        with out_path.open("wb") as output:
            img.save(output)
        print(f"Generated {out_path}")


if __name__ == "__main__":
    main()
