"""Update the ignored OTA header using local, non-echoed prompts."""

import argparse
import getpass
import json
import os
from pathlib import Path
import re
import tempfile
import warnings

from check_ota_config import ROOT, https_origin, macro, verify_tls

HEADER = ROOT / "firmware/common/ota.local.h"


def set_macro(header, name, value):
    definition = re.compile(
        rf'(?m)^(#define[ \t]+{name}[ \t]+)(?:R"([^()\s]*)\([\s\S]*?\)\2"|'
        r'"(?:[^"\\\r\n]|\\.)*"(?:[ \t]*\\\r?\n[ \t]*"(?:[^"\\\r\n]|\\.)*")*)'
        r'(?=[ \t]*(?://[^\r\n]*)?$)'
    )
    encoded = json.dumps(value, ensure_ascii=False)
    updated, count = definition.subn(lambda match: match[1] + encoded, header)
    if count != 1:
        raise ValueError("Expected exactly one editable OTA definition")
    return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ca", type=Path, help="Trusted public PEM for the configured CoreIOT origin")
    parser.add_argument("--ca-only", action="store_true", help="Install only the verified CA")
    args = parser.parse_args()
    if args.ca_only and not args.ca:
        parser.error("--ca-only requires --ca")
    if not args.ca_only and not os.isatty(0):
        parser.error("Run this command in your own interactive terminal")
    temporary = None
    try:
        content = (HEADER if HEADER.exists() else HEADER.with_name("ota.example.h")).read_text(encoding="utf-8-sig")
        origin = macro(content, "SH_OTA_ORIGIN")
        if not args.ca_only:
            host = input("CoreIOT HTTPS origin [keep existing]: ").strip()
            ssid = input("2.4 GHz Wi-Fi SSID on the existing ESP-NOW channel [keep existing]: ")
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                password = getpass.getpass("Wi-Fi password [keep existing]: ")
                token = getpass.getpass("Dedicated CoreIOT OTA device access token [keep existing]: ").strip()
            if ssid and (not password and ssid != macro(content, "SH_OTA_SSID")):
                raise ValueError("Enter the password for a changed SSID")
            for name, value in (("SH_OTA_ORIGIN", host), ("SH_OTA_SSID", ssid),
                                ("SH_OTA_WIFI_PASSWORD", password), ("SH_OTA_TOKEN", token)):
                if value:
                    content = set_macro(content, name, value)
            origin = macro(content, "SH_OTA_ORIGIN")
            if (not 1 <= len(macro(content, "SH_OTA_SSID").encode()) <= 32
                    or not 8 <= len(macro(content, "SH_OTA_WIFI_PASSWORD").encode()) <= 63
                    or not re.fullmatch(r"[A-Za-z0-9._~-]+", macro(content, "SH_OTA_TOKEN"))
                    or "\x00" in content):
                raise ValueError("Valid SSID, WPA2 password and OTA device token are required")
        ca = args.ca.read_text(encoding="ascii") if args.ca else macro(content, "SH_OTA_CA")
        parsed = https_origin(origin)
        if not parsed or not verify_tls(parsed, ca):
            raise ValueError("CA must verify the configured HTTPS origin with TLS 1.2")
        if args.ca:
            content = set_macro(content, "SH_OTA_CA", ca)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=HEADER.parent,
                                         prefix="ota.local.", suffix=".tmp", delete=False) as output:
            temporary = Path(output.name)
            output.write(content)
        temporary.replace(HEADER)
    except (EOFError, OSError, ValueError, getpass.GetPassWarning):
        parser.error("OTA configuration was not saved. Check the input and TLS trust, then retry locally.")
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
    print("Saved the local OTA header. TLS 1.2 hostname and certificate verification passed.")


if __name__ == "__main__":
    main()
