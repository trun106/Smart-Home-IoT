"""Validate the local OTA header and optionally inspect CoreIOT without printing secrets."""

import argparse
import ast
import http.client
import json
from pathlib import Path
import re
import ssl
import socket
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ASSIGNMENT_KEYS = "fw_title,fw_version,fw_size,fw_checksum,fw_checksum_algorithm"
TITLE = "smart-home-coordinator-yolouno"
SLOT = 0x1E0000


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


def https_origin(origin):
    try:
        url = urlsplit(origin)
        if (url.scheme == "https" and url.hostname and url.username is None and url.password is None
                and not url.path and not url.query and not url.fragment
                and not re.search(r"[\s\\?#]", origin) and (url.port is None or url.port > 0)):
            return url
    except ValueError:
        pass
    return None


def wifi_security(header):
    if not re.search(r"(?m)^\s*#define\s+SH_OTA_WIFI_SECURITY\b", header):
        return "protected"
    return macro(header, "SH_OTA_WIFI_SECURITY")


def valid_wifi_password(security, password):
    if security == "open":
        return password == ""
    return security == "protected" and 8 <= len(password.encode()) <= 63 and "\x00" not in password


def trust_context(ca):
    if "-----BEGIN CERTIFICATE-----" not in ca or "PRIVATE KEY-----" in ca:
        raise ValueError("A public CA certificate is required")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.load_verify_locations(cadata=ca)
    if not context.get_ca_certs():
        raise ValueError("The PEM contains no trust anchors")
    return context


def verify_tls(origin, ca):
    with socket.create_connection((origin.hostname, origin.port or 443), timeout=8) as connection:
        with trust_context(ca).wrap_socket(connection, server_hostname=origin.hostname) as tls:
            return tls.version() == "TLSv1.2"


def assignment_status(metadata, expected_version):
    if not isinstance(metadata, dict):
        return "invalid_metadata"
    if not any(key in metadata for key in ASSIGNMENT_KEYS.split(",")):
        return "unassigned"
    if metadata.get("fw_title") != TITLE or metadata.get("fw_version") != expected_version:
        return "title_or_version_mismatch"
    if (type(metadata.get("fw_size")) is not int or not 0 < metadata["fw_size"] <= SLOT
            or metadata.get("fw_checksum_algorithm") != "SHA256"
            or not re.fullmatch(r"[0-9a-fA-F]{64}", str(metadata.get("fw_checksum", "")))):
        return "invalid_size_or_checksum"
    return "matches"


def valid_assignment(metadata, expected_version):
    return assignment_status(metadata, expected_version) == "matches"


def inspect_tenant(origin, ca, token, expected_version, manifest=None):
    result = {"tls_verified": False, "device_token_accepted": False, "assignment_matches": False}
    connection = http.client.HTTPSConnection(origin.hostname, origin.port or 443, timeout=8,
                                             context=trust_context(ca))
    try:
        connection.connect()
        result["tls_verified"] = True
        connection.request("GET", f"/api/v1/{token}/attributes?sharedKeys={ASSIGNMENT_KEYS}")
        response = connection.getresponse()
        result["device_api_http"] = response.status
        if response.status == 200:
            result["device_token_accepted"] = True
            data = response.read(4097)
            if len(data) <= 4096:
                metadata = json.loads(data).get("shared", {})
                result["assignment_status"] = assignment_status(metadata, expected_version)
                result["assignment_matches"] = result["assignment_status"] == "matches"
                if manifest:
                    result["assigned_binary_matches_manifest"] = (
                        result["assignment_matches"] and manifest["version"] == expected_version
                        and metadata["fw_size"] == manifest["fw_size"]
                        and metadata["fw_checksum"].lower() == manifest["fw_checksum"].lower()
                    )
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        result["device_api_failed"] = True
    finally:
        connection.close()
    return result


def inspect(ota_header, radio_header, wifi_channel):
    ca = macro(ota_header, "SH_OTA_CA")
    try:
        trust_context(ca)
        ca_valid = True
    except (ssl.SSLError, ValueError):
        ca_valid = False
    channel = re.search(r"(?m)^\s*#define\s+SH_CHANNEL\s+(\d+)\b", radio_header)
    ssid = macro(ota_header, "SH_OTA_SSID")
    password = macro(ota_header, "SH_OTA_WIFI_PASSWORD")
    token = macro(ota_header, "SH_OTA_TOKEN")
    return {
        "ssid_configured": 0 < len(ssid.encode()) <= 32,
        "wifi_security_valid": wifi_security(ota_header) in ("open", "protected"),
        "wifi_password_valid": valid_wifi_password(wifi_security(ota_header), password),
        "https_origin_valid": bool(https_origin(macro(ota_header, "SH_OTA_ORIGIN"))),
        "token_configured": bool(re.fullmatch(r"[A-Za-z0-9._~-]+", token)),
        "ca_pem_parses": ca_valid,
        "ntp_configured": bool(re.fullmatch(r"[A-Za-z0-9.-]+", macro(ota_header, "SH_OTA_NTP"))),
        "channel_matches": bool(channel and 1 <= wifi_channel <= 14 and int(channel[1]) == wifi_channel),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ota", type=Path, default=ROOT / "firmware/common/ota.local.h")
    parser.add_argument("--radio", type=Path, default=ROOT / "firmware/common/config.local.h")
    parser.add_argument("--wifi-channel", type=int, required=True,
                        help="Observed channel of the configured OTA SSID")
    parser.add_argument("--check-tenant", action="store_true", help="Read OTA attributes over verified TLS")
    parser.add_argument("--manifest", type=Path, help="Compare the assigned image size and checksum")
    args = parser.parse_args()
    if not args.ota.is_file() or not args.radio.is_file():
        print(json.dumps({"local_ota_header_present": args.ota.is_file(),
                          "local_radio_header_present": args.radio.is_file()}))
        return 2
    try:
        ota = args.ota.read_text(encoding="utf-8-sig")
        checks = inspect(ota, args.radio.read_text(encoding="utf-8-sig"), args.wifi_channel)
        passed = all(checks.values())
        if args.manifest and not args.check_tenant:
            parser.error("--manifest requires --check-tenant")
        result = {"wifi_security": wifi_security(ota), **checks}
        if args.check_tenant and all(checks[key] for key in ("https_origin_valid", "ca_pem_parses", "token_configured")):
            manifest = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest else None
            tenant = inspect_tenant(https_origin(macro(ota, "SH_OTA_ORIGIN")), macro(ota, "SH_OTA_CA"),
                                    macro(ota, "SH_OTA_TOKEN"), "3.0.1", manifest)
            result["tenant"] = tenant
            passed = passed and tenant["device_token_accepted"]
            if args.manifest:
                passed = passed and tenant.get("assigned_binary_matches_manifest", False)
    except (OSError, UnicodeError):
        parser.error("Could not read the local OTA or radio header")
    except (ValueError, TypeError, KeyError):
        parser.error("Invalid local OTA manifest or configuration")
    print(json.dumps(result, indent=2))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
