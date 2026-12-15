"""Validate the local OTA header without connecting to a network or printing secrets."""

import argparse
import ast
import json
from pathlib import Path
import re
import ssl
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def macro(header, name):
    match = re.search(rf"(?m)^\s*#define\s+{name}\s+([^\n]+)", header)
    if not match:
        return ""
    offset = match.start(1)
    raw = re.match(r'R"([^()\s]*)\((.*?)\)\1"', header[offset:], re.S)
    if raw:
        return raw[2]
    content = re.sub(r"\\\r?\n\s*", " ", header[offset:]).splitlines()[0]
    chunks = re.match(r'(?:\s*"(?:[^"\\]|\\.)*")+', content)
    if not chunks:
        return ""
    try:
        return ast.literal_eval(chunks[0])
    except (SyntaxError, ValueError):
        return ""


def inspect(ota_header, radio_header, wifi_channel):
    origin = macro(ota_header, "SH_OTA_ORIGIN")
    try:
        url = urlsplit(origin)
        https = (url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
                 and not url.path and not url.query and not url.fragment and not re.search(r"\s", origin))
        if url.port is not None:
            https = https and url.port > 0
    except ValueError:
        https = False
    ca = macro(ota_header, "SH_OTA_CA")
    try:
        ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_verify_locations(cadata=ca)
        ca_valid = "-----BEGIN CERTIFICATE-----" in ca
    except (ssl.SSLError, ValueError):
        ca_valid = False
    channel = re.search(r"(?m)^\s*#define\s+SH_CHANNEL\s+(\d+)\b", radio_header)
    ssid = macro(ota_header, "SH_OTA_SSID")
    token = macro(ota_header, "SH_OTA_TOKEN")
    return {
        "ssid_configured": 0 < len(ssid.encode()) <= 32,
        "https_origin_valid": bool(https),
        "token_configured": bool(re.fullmatch(r"[A-Za-z0-9._~-]+", token)),
        "ca_pem_parses": ca_valid,
        "ntp_configured": bool(re.fullmatch(r"[A-Za-z0-9.-]+", macro(ota_header, "SH_OTA_NTP"))),
        "channel_matches": bool(channel and int(channel[1]) == wifi_channel),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ota", type=Path, default=ROOT / "firmware/common/ota.local.h")
    parser.add_argument("--radio", type=Path, default=ROOT / "firmware/common/config.local.h")
    parser.add_argument("--wifi-channel", type=int, choices=range(1, 15), required=True)
    args = parser.parse_args()
    if not args.ota.is_file() or not args.radio.is_file():
        print(json.dumps({"local_ota_header_present": args.ota.is_file(),
                          "local_radio_header_present": args.radio.is_file()}))
        return 2
    try:
        checks = inspect(args.ota.read_text(encoding="utf-8-sig"),
                         args.radio.read_text(encoding="utf-8-sig"), args.wifi_channel)
    except (OSError, UnicodeError):
        parser.error("Could not read the local OTA or radio header")
    print(json.dumps(checks, indent=2))
    return 0 if all(checks.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
