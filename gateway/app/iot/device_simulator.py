"""Software simulator for YoloUNO room nodes (Living Room & Bedroom)."""

from __future__ import annotations

import copy
import random
import time
from typing import Any

from app.schemas import (
    DeviceAction,
    MockSensorUpdate,
    QrProvisionPayload,
    RoomState,
    SensorData,
    TelemetryPayload,
    utc_now,
)

DEFAULT_ROOM_PRESETS: dict[str, dict[str, Any]] = {
    "living_room": {
        "name": "Living Room",
        "node_id": "node_living_room",
        "sensors": {"temperature": 31.5, "humidity": 68.0, "motion": True, "light": 420},
        "devices": {"fan": False, "led": False},
        "ambient_temp": 31.5,
    },
    "bedroom": {
        "name": "Bedroom",
        "node_id": "node_bedroom",
        "sensors": {"temperature": 26.5, "humidity": 60.0, "motion": False, "light": None},
        "devices": {
            "fan": False,
            "rgb_led": {"on": False, "color": "#FFFFFF", "brightness": 100},
        },
        "ambient_temp": 26.5,
    },
}


class DeviceSimulator:
    """Simulates multi-room YoloUNO telemetry and actuator state changes."""

    def __init__(self, registry: dict[str, Any] | None = None) -> None:
        self._rooms: dict[str, RoomState] = {}
        self._ambient: dict[str, float] = {}
        self._init_from_registry(registry or {})

    def _init_from_registry(self, registry: dict[str, Any]) -> None:
        rooms_cfg = registry.get("rooms", {})
        if not rooms_cfg:
            for room_id, preset in DEFAULT_ROOM_PRESETS.items():
                self._rooms[room_id] = RoomState(
                    room=room_id,
                    name=preset["name"],
                    node_id=preset["node_id"],
                    sensors=SensorData(**preset["sensors"]),
                    devices=copy.deepcopy(preset["devices"]),
                )
                self._ambient[room_id] = preset["ambient_temp"]
            return

        for room_id, cfg in rooms_cfg.items():
            preset = DEFAULT_ROOM_PRESETS.get(room_id, {})
            sensors_dict = preset.get(
                "sensors",
                {"temperature": 28.0, "humidity": 60.0, "motion": False, "light": None},
            )
            devices_dict: dict[str, Any] = {}
            for dev_name, dev_cfg in cfg.get("devices", {}).items():
                if dev_cfg.get("type") == "rgb_light":
                    devices_dict[dev_name] = {"on": False, "color": "#FFFFFF", "brightness": 100}
                else:
                    devices_dict[dev_name] = False

            self._rooms[room_id] = RoomState(
                room=room_id,
                name=cfg.get("name", room_id.replace("_", " ").title()),
                node_id=cfg.get("node_id", f"node_{room_id}"),
                sensors=SensorData(**sensors_dict),
                devices=devices_dict,
            )
            self._ambient[room_id] = float(sensors_dict.get("temperature") or 28.0)

    def get_rooms(self) -> dict[str, RoomState]:
        """Return shallow copy of current simulated room states."""
        return {k: v.model_copy(deep=True) for k, v in self._rooms.items()}

    def tick(self) -> list[TelemetryPayload]:
        """Advance simulated room physics by one step and return telemetry packets."""
        packets: list[TelemetryPayload] = []
        now = utc_now()

        for room_id, state in self._rooms.items():
            temp = state.sensors.temperature
            if temp is not None:
                ambient = self._ambient.get(room_id, 28.0)
                fan_on = bool(state.devices.get("fan", False))
                if fan_on:
                    temp = max(24.0, temp - 0.2)
                else:
                    drift = 0.05 if temp < ambient else -0.02
                    temp = temp + drift + random.uniform(-0.05, 0.05)
                state.sensors.temperature = round(temp, 2)

            if state.sensors.humidity is not None:
                hum = state.sensors.humidity + random.uniform(-0.2, 0.2)
                state.sensors.humidity = round(max(30.0, min(95.0, hum)), 1)

            state.updated_at = now
            packets.append(
                TelemetryPayload(
                    node_id=state.node_id,
                    room=room_id,
                    temperature=state.sensors.temperature,
                    humidity=state.sensors.humidity,
                    motion=state.sensors.motion,
                    light=state.sensors.light,
                    devices=copy.deepcopy(state.devices),
                    timestamp=now,
                    **(state.sensors.model_extra or {}),
                )
            )
        return packets

    def apply_command(self, action: DeviceAction) -> Any:
        """Apply an actuation command to a simulated room device and return new state."""
        state = self._rooms.get(action.room)
        if state is None:
            raise KeyError(f"Unknown simulated room: {action.room}")
        if action.device not in state.devices:
            raise KeyError(f"Unknown device '{action.device}' in room '{action.room}'")

        current = state.devices[action.device]
        if isinstance(current, dict):
            updated = dict(current)
            if action.action == "on":
                updated["on"] = True
            elif action.action == "off":
                updated["on"] = False
            elif action.action == "color":
                updated["on"] = True
            if "color" in action.params and action.params["color"] is not None:
                updated["color"] = str(action.params["color"])
            if "brightness" in action.params and action.params["brightness"] is not None:
                updated["brightness"] = max(0, min(100, int(action.params["brightness"])))
            state.devices[action.device] = updated
        else:
            state.devices[action.device] = action.action == "on"

        state.updated_at = utc_now()
        return copy.deepcopy(state.devices[action.device])

    def set_sensors(self, room: str, update: MockSensorUpdate) -> RoomState:
        """Override simulated sensor readings for scenario testing."""
        state = self._rooms.get(room)
        if state is None:
            raise KeyError(f"Unknown simulated room: {room}")

        if update.temperature is not None:
            state.sensors.temperature = update.temperature
            self._ambient[room] = update.temperature
        if update.humidity is not None:
            state.sensors.humidity = update.humidity
        if update.motion is not None:
            state.sensors.motion = update.motion
        if update.light is not None:
            state.sensors.light = update.light
        if update.model_extra:
            for key, val in update.model_extra.items():
                setattr(state.sensors, key, val)

        state.updated_at = utc_now()
        return state.model_copy(deep=True)

    def provision_node(self, payload: QrProvisionPayload) -> RoomState:
        """Add or update a simulated room node from a QR provisioning payload."""
        devices_dict: dict[str, Any] = {}
        for dev_name, dev_meta in payload.devices.items():
            if isinstance(dev_meta, dict) and dev_meta.get("type") == "rgb_light":
                devices_dict[dev_name] = {"on": False, "color": "#FFFFFF", "brightness": 100}
            elif isinstance(dev_meta, (bool, dict)):
                devices_dict[dev_name] = dev_meta
            else:
                devices_dict[dev_name] = False

        if not devices_dict:
            devices_dict = {"fan": False, "led": False}

        room_state = RoomState(
            room=payload.room,
            name=payload.name or payload.room.replace("_", " ").title(),
            node_id=payload.node_id,
            online=True,
            sensors=SensorData(temperature=28.0, humidity=60.0, motion=False),
            devices=devices_dict,
        )
        self._rooms[payload.room] = room_state
        self._ambient[payload.room] = 28.0
        return room_state.model_copy(deep=True)


if __name__ == "__main__":
    sim = DeviceSimulator()
    print("Starting standalone DeviceSimulator (Ctrl+C to stop)...")
    try:
        while True:
            for pkt in sim.tick():
                print(pkt.model_dump_json())
            time.sleep(2.0)
    except KeyboardInterrupt:
        print("\nSimulator stopped.")
