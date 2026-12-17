import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from check_ota_config import TITLE, https_origin, inspect, macro, valid_assignment
from configure_ota import set_macro


def test_local_header_update_changes_only_the_requested_field():
    original = '#define SH_OTA_CA R"PEM(old\nca)PEM" // CA\n#define SH_OTA_TOKEN "private"\n'
    certificate = "-----BEGIN CERTIFICATE-----\nline\n-----END CERTIFICATE-----\n"
    written = set_macro(original, "SH_OTA_CA", certificate)
    assert macro(written, "SH_OTA_CA") == certificate
    assert written.endswith(' // CA\n#define SH_OTA_TOKEN "private"\n')
    with pytest.raises(ValueError):
        set_macro(original + original, "SH_OTA_CA", certificate)


def test_configuration_requires_valid_band_channel_and_wifi_passphrase():
    ota = ('#define SH_OTA_ORIGIN "https://example.test"\n#define SH_OTA_SSID "lab"\n'
           '#define SH_OTA_WIFI_PASSWORD "short"\n')
    radio = "#define SH_CHANNEL 6\n"
    assert not inspect(ota, radio, 157)["channel_matches"]
    assert not inspect(ota, radio, 6)["wifi_password_configured"]
    assert inspect(set_macro(ota, "SH_OTA_WIFI_PASSWORD", 'eight"\\characters'), radio, 6)["wifi_password_configured"]
    assert https_origin("https://example.test")
    assert https_origin("https://example.test/path") is None
    assert https_origin("https://user@example.test") is None


def test_assignment_is_exact_and_fits_the_yolo_uno_slot():
    assignment = {"fw_title": TITLE, "fw_version": "3.0.1", "fw_size": 600_000,
                  "fw_checksum_algorithm": "SHA256", "fw_checksum": "A" * 64}
    assert valid_assignment(assignment, "3.0.1")
    assert not valid_assignment({**assignment, "fw_size": 0x1E0001}, "3.0.1")
    assert not valid_assignment({**assignment, "fw_size": True}, "3.0.1")
    assert not valid_assignment({**assignment, "fw_checksum": "g" * 64}, "3.0.1")
    assert not valid_assignment(assignment, "3.0.0")
