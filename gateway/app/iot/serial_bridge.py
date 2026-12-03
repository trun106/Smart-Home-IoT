"""USB Serial bridge between FastAPI and ESP32-WROOM (with Python simulator fallback)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from typing import Any, Callable

import serial

from app.iot.device_simulator import DeviceSimulator
from app.schemas import (
    DeviceAction,
    MockSensorUpdate,
    QrProvisionPayload,
    RoomState,
    SensorData,
    TelemetryPayload,
    utc_now,
)

logger = logging.getLogger(__name__)


class SerialBridge:
    """Manages bidirectional communication with ESP32-WROOM or the software simulator."""

    def __init__(
        self,
        registry: dict[str, Any] | None = None,
        mock_mode: bool | None = None,
        port: str | None = None,
        baudrate: int | None = None,
        tick_seconds: float | None = None,
    ) -> None:
        self.registry = registry or {}
        if mock_mode is None:
            self.mock_mode = os.getenv("MOCK_SERIAL", "true").strip().lower() in {"1", "true", "yes"}
        else:
            self.mock_mode = mock_mode

        self.port = port or os.getenv("SERIAL_PORT", "/dev/cu.usbserial-0001")
        self.baudrate = baudrate or int(os.getenv("SERIAL_BAUDRATE", "115200"))
        self.tick_seconds = tick_seconds or float(os.getenv("SIMULATOR_TICK_SECONDS", "3.0"))

        self.simulator = DeviceSimulator(self.registry)
        self.rooms: dict[str, RoomState] = self.simulator.get_rooms()
        self._listeners: list[Callable[[TelemetryPayload], Any]] = []

        self._running = False
        self._mock_task: asyncio.Task[None] | None = None
        self._serial_conn: serial.Serial | None = None
        self._serial_thread: threading.Thread | None = None

    def register_telemetry_listener(self, callback: Callable[[TelemetryPayload], Any]) -> None:
        """Register a callback invoked whenever new telemetry arrives."""
        self._listeners.append(callback)

    async def start(self) -> None:
        """Start background telemetry collection (simulator loop or USB Serial reader)."""
        if self._running:
            return
        self._running = True

        if self.mock_mode:
            logger.info("SerialBridge starting in MOCK_SERIAL mode (tick=%.1fs)", self.tick_seconds)
            self._mock_task = asyncio.create_task(self._mock_loop())
        else:
            logger.info("SerialBridge opening USB serial port %s @ %d", self.port, self.baudrate)
            self._serial_conn = serial.Serial(self.port, self.baudrate, timeout=1.0)
            self._serial_thread = threading.Thread(target=self._serial_read_loop, daemon=True)
            self._serial_thread.start()

    async def stop(self) -> None:
        """Stop background telemetry tasks and close serial port if open."""
        self._running = False
        if self._mock_task is not None:
            self._mock_task.cancel()
            try:
                await self._mock_task
            except asyncio.CancelledError:
                pass
            self._mock_task = None

        if self._serial_conn is not None and self._serial_conn.is_open:
            self._serial_conn.close()
            self._serial_conn = None

    async def _mock_loop(self) -> None:
        while self._running:
            for pkt in self.simulator.tick():
                self._ingest_telemetry(pkt)
            await asyncio.sleep(self.tick_seconds)

    def _serial_read_loop(self) -> None:
        while self._running and self._serial_conn is not None:
            try:
                raw_line = self._serial_conn.readline().decode("utf-8", errors="ignore").strip()
                if not raw_line or not raw_line.startswith("{"):
                    continue
                data = json.loads(raw_line)
                if "room" in data and "node_id" in data:
                    pkt = TelemetryPayload(**data)
                    self._ingest_telemetry(pkt)
            except Exception as exc:
                logger.warning("Serial read error: %s", exc)

    def _ingest_telemetry(self, pkt: TelemetryPayload) -> None:
        existing = self.rooms.get(pkt.room)
        if existing is None:
            room_cfg = self.registry.get("rooms", {}).get(pkt.room, {})
            existing = RoomState(
                room=pkt.room,
                name=room_cfg.get("name", pkt.room.replace("_", " ").title()),
                node_id=pkt.node_id,
                online=True,
                sensors=SensorData(),
                devices=dict(pkt.devices),
            )
            self.rooms[pkt.room] = existing

        merged_extras = dict(existing.sensors.model_extra or {})
        if pkt.model_extra:
            merged_extras.update(pkt.model_extra)

        existing.online = True
        existing.sensors = SensorData(
            temperature=pkt.temperature,
            humidity=pkt.humidity,
            motion=pkt.motion,
            light=pkt.light,
            **merged_extras,
        )
        if pkt.devices:
            existing.devices.update(pkt.devices)
        existing.updated_at = pkt.timestamp

        for listener in self._listeners:
            try:
                listener(pkt)
            except Exception as exc:
                logger.warning("Telemetry listener failed: %s", exc)

    def get_rooms(self) -> dict[str, RoomState]:
        """Return current room states."""
        return {k: v.model_copy(deep=True) for k, v in self.rooms.items()}

    def get_room(self, room: str) -> RoomState | None:
        """Return state for a single room, or None if not found."""
        state = self.rooms.get(room)
        return state.model_copy(deep=True) if state is not None else None

    async def send_command(self, action: DeviceAction) -> Any:
        """Dispatch an actuation command to the simulator or USB Serial Coordinator."""
        if self.mock_mode:
            new_state = self.simulator.apply_command(action)
            if action.room in self.rooms:
                self.rooms[action.room].devices[action.device] = new_state
                self.rooms[action.room].updated_at = utc_now()
            return new_state

        if self._serial_conn is None or not self._serial_conn.is_open:
            raise RuntimeError("USB Serial port is not open")

        packet = {
            "room": action.room,
            "device": action.device,
            "method": action.rpc_method,
            "action": action.action,
            "params": action.params,
        }
        line = json.dumps(packet) + "\n"
        self._serial_conn.write(line.encode("utf-8"))
        self._serial_conn.flush()

        # Optimistically update local state cache
        if action.room in self.rooms and action.device in self.rooms[action.room].devices:
            cur = self.rooms[action.room].devices[action.device]
            if isinstance(cur, dict):
                updated = dict(cur)
                updated["on"] = action.action != "off"
                if "color" in action.params and action.params["color"] is not None:
                    updated["color"] = action.params["color"]
                if "brightness" in action.params and action.params["brightness"] is not None:
                    updated["brightness"] = action.params["brightness"]
                self.rooms[action.room].devices[action.device] = updated
            else:
                self.rooms[action.room].devices[action.device] = action.action == "on"
            self.rooms[action.room].updated_at = utc_now()
            return self.rooms[action.room].devices[action.device]
        return {"dispatched": True}

    def set_mock_sensors(self, room: str, update: MockSensorUpdate) -> RoomState:
        """Override simulated sensor values for testing."""
        if not self.mock_mode:
            raise RuntimeError("Mock sensor overrides are only available when MOCK_SERIAL=true")
        updated = self.simulator.set_sensors(room, update)
        self.rooms[room] = updated
        return updated

    def provision_node(self, payload: QrProvisionPayload) -> RoomState:
        """Register a newly scanned room node into the bridge."""
        room_state = self.simulator.provision_node(payload)
        self.rooms[payload.room] = room_state
        return room_state
