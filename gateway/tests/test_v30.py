"""Regression tests for Yolo UNO provisioning, manifest isolation and telemetry."""

import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def provision(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import setup_hardware
    return setup_hardware


def test_probe_uses_s3_rom_flash_geometry_and_binary_keys(provision):
    transcript = ("Chip is ESP32-S3 (revision v0.2)\n"
                  "Features: WiFi, BLE, Embedded PSRAM 8MB (AP_3v3)\n"
                  "MAC: 34:85:18:12:34:56\nDetected flash size: 16MB\n")
    info = provision.parse_rom_report(transcript)
    assert info["station_mac"] == "34:85:18:12:34:56" and info["flash_bytes"] == 16 * 1048576
    assert info["psram_reported"].startswith("Embedded PSRAM")
    with pytest.raises(ValueError, match="at least 4 MB"):
        provision.parse_rom_report(transcript.replace("16MB", "2MB"))
    with pytest.raises(ValueError, match="Could not verify"):
        provision.parse_rom_report(transcript.replace("Chip is ESP32-S3", "Chip is ESP32"))
    boards = {role: {**info, "station_mac": f"34:85:18:12:34:0{index}"}
              for index, role in enumerate(provision.ROLES)}
    header = provision.private_header(boards, 6, True, False, True, False)
    keys = [line.split('"')[1] for line in header.splitlines() if "_KEY " in line]
    assert len(set(keys)) == 3
    assert all(len(bytes.fromhex(key.replace("\\x", ""))) == 16 for key in keys)
    assert "SH_LIVING_LED_NEOPIXEL 1" in header and "SH_BEDROOM_FAN_SINGLE_INPUT 0" in header


def test_flashing_matches_rom_mac_and_handles_cdc_reenumeration(provision, monkeypatch):
    import flash_all

    expected = {"station_mac": "34:85:18:12:34:56", "flash_bytes": 8 * 1048576}
    with pytest.raises(ValueError, match="Wrong board"):
        flash_all.verify_assignment(expected, {**expected, "station_mac": "34:85:18:12:34:58"})
    ports = [{"port": "COM8", "vid": "303A", "bluetooth": True},
             {"port": "COM3", "vid": "303A", "bluetooth": False},
             {"port": "COM12", "vid": "303A", "bluetooth": False}]
    monkeypatch.setattr(flash_all, "enumerate_ports", lambda: ports)
    diag = {"station_mac": expected["station_mac"], "role": "coordinator", "firmware": "3.0.0",
            "native_usb_cdc": True, "encrypted_peers": True}
    monkeypatch.setattr(flash_all, "inspect", lambda port, *_: {"diagnostic": diag} if port == "COM12" else {})
    assert flash_all.await_firmware("COM3", "coordinator", expected["station_mac"], "3.0.0") == ("COM12", True)


def test_sensor_diagnostics_and_coreiot_advertise_the_same_capabilities(provision):
    registry = yaml.safe_load((ROOT / "gateway/config/devices.yaml").read_text(encoding="utf-8"))
    coreiot = json.loads((ROOT / "coreiot/examples/entities.json").read_text(encoding="utf-8"))
    base = {"temperature", "humidity", "motion"}
    for room, sensors in {"living_room": base | {"light"}, "bedroom": base}.items():
        configured = registry["rooms"][room]
        assert set(configured["sensors"]) == sensors
        child = coreiot["rooms"][configured["node_id"]]
        assert set(child["telemetry"]) & (base | {"light"}) == sensors
        assert set(child["rpc"]) == {device["rpc_method"] for device in configured["devices"].values()}


def test_s3_manifest_refuses_other_chip_slot_or_release(provision, tmp_path):
    from package_ota import package

    image = tmp_path / "firmware.bin"
    header = bytearray(36)
    header[0], header[3], header[12] = 0xE9, 0x20, 9
    header[32:36] = bytes.fromhex("3254cdab")
    marker = b"smart-home-coordinator-yolouno@3.0.1\x00"
    image.write_bytes(header + marker)
    manifest = package(image, "3.0.1", "esp32s3")
    assert manifest["chip"] == "esp32s3" and manifest["coordinator_default_slot_bytes"] == 0x1E0000
    with pytest.raises(ValueError, match="not built for esp32"):
        package(image, "3.0.1", "esp32")
    with pytest.raises(ValueError, match="version and title"):
        package(image, "3.0.0", "esp32s3")
    header[3] = 0x30
    image.write_bytes(header + marker)
    with pytest.raises(ValueError, match="flash layout"):
        package(image, "3.0.1", "esp32s3")


def test_flash_guard_rejects_inconsistent_radio_channels(provision):
    import flash_all

    flash_all.verify_deployment_channel({"channel": 11}, "#define SH_CHANNEL 11 // shared channel\n")
    for header in ("#define SH_CHANNEL 6\n", "", "#define SH_CHANNEL 11\n#define SH_CHANNEL 6\n"):
        with pytest.raises(ValueError, match="same ESP-NOW channel"):
            flash_all.verify_deployment_channel({"channel": 11}, header)


def test_serial_missing_sensor_replaces_previous_value():
    from app.main import load_registry
    from app.iot.serial_bridge import SerialBridge

    bridge = SerialBridge(load_registry(), mock_mode=False)
    packet = {"v": 1, "type": "telemetry", "node_id": "node_bedroom", "room": "bedroom",
              "boot": 1, "seq": 1, "temperature": 25.0, "humidity": 60.0, "motion": False,
              "light": 4095, "ml_class": 1, "devices": {}}
    bridge.ingest_line(json.dumps(packet).encode())
    room = bridge.get_room("bedroom")
    assert room.sensors.temperature == 25.0 and room.sensors.motion is False
    assert room.sensors.light is None and room.sensors.model_extra["ml_class"] == 1
    del packet["temperature"], packet["humidity"]
    packet["seq"] = 2
    bridge.ingest_line(json.dumps(packet).encode())
    assert bridge.get_room("bedroom").sensors.temperature is None
