"""Update the ignored OTA header using local, non-echoed prompts."""

import argparse
import getpass
import json
import os
from pathlib import Path
import re
import tempfile
import warnings

from check_ota_config import ROOT, https_origin, macro, valid_wifi_password, verify_tls, wifi_security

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


def configure_wifi(header, ssid, security, password=None):
    previous_ssid = macro(header, "SH_OTA_SSID")
    ssid = ssid or previous_ssid
    if security == "open":
        password = ""
    elif password is None and ssid == previous_ssid:
        password = macro(header, "SH_OTA_WIFI_PASSWORD")
    if (not 1 <= len(ssid.encode()) <= 32 or "\x00" in ssid
            or password is None or not valid_wifi_password(security, password)):
        raise ValueError("Check the selected Wi-Fi security, SSID and password")
    header = set_macro(header, "SH_OTA_SSID", ssid)
    header = set_macro(header, "SH_OTA_WIFI_PASSWORD", password)
    if not re.search(r"(?m)^\s*#define\s+SH_OTA_WIFI_SECURITY\b", header):
        return header.rstrip("\n") + f'\n#define SH_OTA_WIFI_SECURITY "{security}"\n'
    return set_macro(header, "SH_OTA_WIFI_SECURITY", security)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ca", type=Path, help="Trusted public PEM for the configured CoreIOT origin")
    parser.add_argument("--ca-only", action="store_true", help="Install only the verified CA")
    parser.add_argument("--open-ssid", help="Set an open SSID and clear its password, keeping the tenant settings")
    args = parser.parse_args()
    if args.ca_only and (not args.ca or args.open_ssid):
        parser.error("--ca-only requires --ca and cannot be combined with --open-ssid")
    if not (args.ca_only or args.open_ssid) and not os.isatty(0):
        parser.error("Run this command in your own interactive terminal")
    temporary = None
    try:
        content = (HEADER if HEADER.exists() else HEADER.with_name("ota.example.h")).read_text(encoding="utf-8-sig")
        origin = macro(content, "SH_OTA_ORIGIN")
        if args.open_ssid:
            content = configure_wifi(content, args.open_ssid, "open")
        elif not args.ca_only:
            host = input("CoreIOT HTTPS origin [keep existing]: ").strip()
            ssid = input("2.4 GHz Wi-Fi SSID on the existing ESP-NOW channel [keep existing]: ")
            security = input("Wi-Fi security (open/protected) [keep existing]: ").strip().lower() or wifi_security(content)
            if security not in ("open", "protected"):
                raise ValueError("Select open or protected Wi-Fi")
            password = None
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                if security == "protected":
                    password = getpass.getpass("Wi-Fi password [keep existing for the same SSID]: ") or None
                token = getpass.getpass("Dedicated CoreIOT OTA device access token [keep existing]: ").strip()
            content = configure_wifi(content, ssid, security, password)
            for name, value in (("SH_OTA_ORIGIN", host), ("SH_OTA_TOKEN", token)):
                if value:
                    content = set_macro(content, name, value)
            origin = macro(content, "SH_OTA_ORIGIN")
        if not args.ca_only and not re.fullmatch(r"[A-Za-z0-9._~-]+", macro(content, "SH_OTA_TOKEN")):
            raise ValueError("A valid OTA device token is required")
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
