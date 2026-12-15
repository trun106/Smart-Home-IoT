"""Event-loop-owned device state and USB serial transport."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from time import monotonic
from typing import Any

import serial
from pydantic import ValidationError

from app.ai.timing import span
from app.iot.device_simulator import DeviceSimulator
from app.schemas import RgbLedState, RoomState, SensorData, TelemetryPayload, utc_now
from app.services.commands import CommandError, CommandService, DeviceRegistry

logger = logging.getLogger(__name__)
VERSION = 1
MAX_LINE = 4096


class SerialBridge:
    def __init__(self, registry=None, mock_mode=None, port=None, baudrate=None, tick_seconds=None):
        self.registry = registry if registry is not None else {}
        self.mock_mode = (
            os.getenv("MOCK_SERIAL", "true").lower() in {"true", "yes", "1"}
            if mock_mode is None else mock_mode
        )
        self.port = port or os.getenv("SERIAL_PORT", "")
        self.baudrate = baudrate or int(os.getenv("SERIAL_BAUDRATE", "115200"))
        self.tick_seconds = tick_seconds or float(os.getenv("SIMULATOR_TICK_SECONDS", "3"))
        self.fresh_seconds = float(os.getenv("NODE_FRESH_SECONDS", "12"))
        self.ack_seconds = float(os.getenv("SERIAL_ACK_SECONDS", "0.65"))
        self.simulator = DeviceSimulator(self.registry) if self.mock_mode else None
        self.rooms = self.simulator.get_rooms() if self.simulator else {
            room: RoomState(room=room, name=cfg["name"], node_id=cfg["node_id"], online=False, updated_at=None)
            for room, cfg in self.registry.get("rooms", {}).items()
        }
        self.coordinator = {}
        self.listeners = []
        self._seen = {}
        self._node_epoch = {}
        self._coordinator_boot = None
        self._serial_conn = None
        self._task = None
        self._awaiting = {}
        self._events = None
        self._write_lock = asyncio.Lock()
        self.commands = CommandService(DeviceRegistry(self.registry), self._dispatch, self.emit)

    def emit(self, kind, room, data):
        if self._events:
            try:
                self._events(kind, room, {"mode": "simulation" if self.mock_mode else "hardware", **data})
            except Exception:
                logger.exception("Could not store gateway event")

    async def start(self):
        if self._task is None:
            self._task = asyncio.create_task(self._mock_loop() if self.mock_mode else self._serial_loop())

    async def stop(self):
        if self._task:
            # Allow the bounded serial read to return before closing the handle.
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
        await self.commands.cancel()

    async def _mock_loop(self):
        while True:
            for packet in self.simulator.tick():
                self._ingest_telemetry(packet)
            await asyncio.sleep(self.tick_seconds)

    async def _serial_loop(self):
        backoff = 0.5
        while True:
            connection = None
            try:
                if not self.port:
                    await asyncio.sleep(5)
                    continue
                # PySerial performs the I/O in a worker. Parsing and state mutations run on the event loop.
                opening = asyncio.create_task(asyncio.to_thread(
                    serial.Serial, self.port, self.baudrate, timeout=0.1, write_timeout=0.2
                ))
                try:
                    connection = await asyncio.shield(opening)
                except asyncio.CancelledError:
                    try:
                        (await opening).close()
                    except (OSError, serial.SerialException):
                        pass
                    raise
                self._serial_conn = connection
                buffer = bytearray()
                dropping = False
                while True:
                    chunk = await asyncio.to_thread(connection.read, min(connection.in_waiting or 1, 512))
                    for byte in chunk:
                        if byte == 10:
                            if buffer and not dropping:
                                self.ingest_line(bytes(buffer))
                            buffer.clear()
                            dropping = False
                        elif len(buffer) >= MAX_LINE:
                            dropping = True
                        elif not dropping:
                            buffer.append(byte)
                    self._expire()
                    if chunk:
                        backoff = 0.5
            except (OSError, serial.SerialException) as exc:
                logger.warning("Serial unavailable (%s)", type(exc).__name__)
            finally:
                self._serial_conn = None
                self.coordinator = {}
                self._node_epoch.clear()
                self._coordinator_boot = None
                self._seen.clear()
                if connection:
                    connection.close()
                for room in self.rooms:
                    self._offline(room)
                for _, _, future in self._awaiting.values():
                    if not future.done():
                        future.set_exception(CommandError("Coordinator disconnected"))
            await asyncio.sleep(backoff)
            backoff = min(10, backoff * 2)

    def _offline(self, room):
        if self.rooms[room].online:
            self.rooms[room].online = False
            self.emit("offline", room, {})
        self._cancel_room(room, "Node offline")

    def _cancel_room(self, room, reason):
        for target, _, future in self._awaiting.values():
            if target == room and not future.done():
                future.set_exception(CommandError(reason))

    def _reset_room(self, room, reason):
        state = self.rooms[room]
        self._cancel_room(room, reason)
        state.online = False
        state.updated_at = None
        state.last_seen_at = None
        state.sensors = SensorData()
        state.devices.clear()
        self.emit("restart", room, {"reason": reason})

    def _expire(self):
        if self.mock_mode:
            return
        for room, seen in self._seen.items():
            if monotonic() - seen > self.fresh_seconds:
                self._offline(room)

    def ingest_line(self, raw):
        """Handle a complete, bounded line from the coordinator."""
        if len(raw) > MAX_LINE:
            return
        try:
            msg = json.loads(raw)
            if not isinstance(msg, dict) or type(msg.get("v")) is not int or msg["v"] != VERSION:
                return
            kind = msg.get("type")
            if kind == "heartbeat" and msg.get("node_id") == "coordinator":
                boot = msg.get("boot")
                if type(boot) is int and self._coordinator_boot is not None and self._coordinator_boot != boot:
                    for room in self.rooms:
                        self._reset_room(room, "Coordinator restarted")
                    self._node_epoch.clear()
                    self._seen.clear()
                if type(boot) is int:
                    self._coordinator_boot = boot
                coordinator = {key: msg[key] for key in (
                    "v", "boot", "firmware", "channel", "rx_drop", "ota_release", "ota_configured",
                    "ota_state", "ota_progress", "ota_target", "ota_error", "ota_started_uptime_ms",
                    "ota_finished_uptime_ms", "ota_rooms",
                ) if key in msg}
                changed = ("boot", "ota_state", "ota_target", "ota_error", "ota_finished_uptime_ms")
                state = coordinator.get("ota_state")
                if isinstance(state, str) and state not in {"IDLE", "DISABLED"} and any(
                        coordinator.get(key) != self.coordinator.get(key) for key in changed):
                    self.emit("ota", "coordinator", coordinator)
                self.coordinator = coordinator
                return
            room = msg.get("room")
            if not isinstance(room, str) or room not in self.rooms or self.rooms[room].node_id != msg.get("node_id"):
                return
            if kind in ("ack", "error"):
                epoch = self._node_epoch.get(room)
                if epoch and type(msg.get("node_boot")) is int and msg["node_boot"] != epoch[0]:
                    return
                ident = msg.get("command_id")
                if isinstance(ident, str):
                    self._accept_ack(room, ident, msg)
            elif kind == "offline":
                self._offline(room)
            elif kind in ("telemetry", "heartbeat", "registration"):
                metrics = {key: msg[key] for key in ("seq", "rx_missed", "boot") if type(msg.get(key)) is int}
                room_config = self.registry["rooms"][room]
                sensors = {key: msg[key] for key in (*room_config.get("sensors", ()),
                                                     *room_config.get("optional_sensors", ())) if key in msg}
                payload = TelemetryPayload(room=room, node_id=msg["node_id"], **sensors)
                if "devices" in msg:
                    if not isinstance(msg["devices"], dict):
                        return
                    payload.devices = {
                        dev: self._validate_state(room, dev, state)
                        for dev, state in msg["devices"].items()
                    }
                if "boot" in metrics and "seq" in metrics:
                    boot, sequence = metrics["boot"], metrics["seq"]
                    previous = self._node_epoch.get(room)
                    if previous and boot == previous[0] and not 0 < (sequence - previous[1]) & 0xFFFFFFFF < 0x80000000:
                        return
                    if previous and boot != previous[0]:
                        self._reset_room(room, "Room node restarted")
                    self._node_epoch[room] = (boot, sequence)
                self._seen[room] = monotonic()
                self.rooms[room].last_seen_at = utc_now()
                firmware = msg.get("firmware")
                if isinstance(firmware, str) and len(firmware) <= 24:
                    self.rooms[room].firmware = firmware
                if kind == "telemetry":
                    if "devices" in msg:
                        self.rooms[room].devices.clear()
                    self._ingest_telemetry(payload, metrics)
                elif not self.rooms[room].online:
                    self.rooms[room].devices.update(payload.devices)
                    self.rooms[room].online = True
                    self.emit("online", room, metrics)
        except (ValueError, TypeError, ValidationError, CommandError):
            logger.debug("Ignoring invalid serial message")

    def _validate_state(self, room, device, state):
        cfg = self.commands.registry.room(room).get("devices", {}).get(device)
        if cfg and cfg["type"] == "rgb_light":
            rgb = RgbLedState.model_validate(state, strict=True)
            return rgb.model_dump()
        if cfg and type(state) is bool:
            return state
        raise CommandError("Invalid device state")

    def _accept_ack(self, room, ident, msg):
        waiting = self._awaiting.get(ident)
        if not waiting:
            # An authenticated node can also report a command from the device web UI.
            if msg.get("origin") == "embedded_web" and msg.get("ok") is True:
                device = msg.get("device")
                if isinstance(device, str):
                    state = self._validate_state(room, device, msg.get("state"))
                    self.rooms[room].devices[device] = state
                    self.emit("command", room, {
                        "command_id": ident, "device": device, "status": "acknowledged", "origin": "embedded_web",
                    })
            return
        expected_room, device, future = waiting
        if expected_room != room or msg.get("device") != device or future.done():
            return
        if msg.get("ok") is True:
            state = self._validate_state(room, device, msg.get("state"))
            self.rooms[room].devices[device] = state
            future.set_result(state)
        else:
            status = "timed_out" if msg.get("error") == "node_ack_timeout" else "failed"
            future.set_exception(CommandError(str(msg.get("error", "Node rejected command")), status))

    def _ingest_telemetry(self, packet, metrics=None):
        room = self.rooms.get(packet.room)
        if not room or room.node_id != packet.node_id:
            return
        was_online = room.online
        room.online = True
        room.sensors = SensorData(
            temperature=packet.temperature, humidity=packet.humidity,
            motion=packet.motion, light=packet.light, **(packet.model_extra or {}),
        )
        room.devices.update(packet.devices)
        room.updated_at = packet.timestamp
        room.last_seen_at = packet.timestamp
        if not was_online:
            self.emit("online", packet.room, {})
        self.emit("telemetry", packet.room, {
            **room.sensors.model_dump(exclude_none=True), **(metrics or {}),
        })
        for callback in self.listeners:
            try:
                callback(packet)
            except Exception:
                logger.exception("Telemetry subscriber failed")

    def get_rooms(self):
        self._expire()
        return {key: state.model_copy(deep=True) for key, state in self.rooms.items()}

    def get_room(self, room):
        self._expire()
        state = self.rooms.get(room)
        return state.model_copy(deep=True) if state else None

    async def send_command(self, action: Any):
        _, state = await self.commands.execute(action)
        return state

    async def _dispatch(self, action, command_id):
        if self.simulator:
            state = self.simulator.apply_command(action)
            self.rooms[action.room].devices[action.device] = state
            return state
        self._expire()
        room = self.rooms[action.room]
        connection = self._serial_conn
        if not room.online or connection is None:
            raise CommandError("Node or serial coordinator is offline")
        line = json.dumps({
            "v": VERSION, "type": "command", "command_id": command_id,
            "node_id": room.node_id, "room": action.room,
            "device": action.device, "action": action.action, "params": action.params,
        }, separators=(",", ":")).encode() + b"\n"
        future = asyncio.get_running_loop().create_future()
        self._awaiting[command_id] = (action.room, action.device, future)
        try:
            for _ in range(2):
                if future.done():
                    return future.result()
                async with self._write_lock:
                    with span("serial_write"):
                        await asyncio.to_thread(connection.write, line)
                try:
                    with span("hardware_ack_wait"):
                        return await asyncio.wait_for(asyncio.shield(future), self.ack_seconds)
                except asyncio.TimeoutError:
                    continue
            raise CommandError("No application acknowledgement from coordinator", "timed_out")
        except (OSError, serial.SerialException) as exc:
            raise CommandError("Serial write failed") from exc
        finally:
            self._awaiting.pop(command_id, None)
            if future.done() and not future.cancelled():
                future.exception()
            future.cancel()

    def set_mock_sensors(self, room, update):
        if not self.simulator:
            raise RuntimeError("Sensor overrides require simulation mode")
        updated = self.simulator.set_sensors(room, update)
        self.rooms[room] = updated
        return updated

    def provision_node(self, payload):
        if not self.simulator:
            raise RuntimeError("Hardware peers require explicit MAC and key configuration")
        state = self.simulator.provision_node(payload)
        self.rooms[payload.room] = state
        return state
