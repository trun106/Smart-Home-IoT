"""CoreIOT MQTT Gateway adapter with bounded buffering and child RPC."""

import asyncio
import json
import logging
import os
from collections import deque

from paho.mqtt import client as mqtt

from app.iot.coreiot_rpc import execute_rpc

logger = logging.getLogger(__name__)
PREFIX = "v1/gateway/"
RPC = PREFIX + "rpc"


class CoreIotGateway:
    def __init__(self, bridge, client=None):
        self.bridge = bridge
        self.client = client or mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.max_inflight_messages_set(16)
        self.client.max_queued_messages_set(64)
        self.client.reconnect_delay_set(1, 30)
        self.connected = False
        self.generation = 0
        # A broker PUBACK confirms transport. Tenant provisioning is verified separately.
        self.announced = set()
        self.states = {}
        self.next_health = 0.0
        self.dropped = 0
        self.buffer = deque(maxlen=256)
        self.inbox = asyncio.Queue(maxsize=32)
        self.tasks = []
        self.loop = None

    @classmethod
    def configured(cls, bridge):
        token = os.getenv("COREIOT_TOKEN", "")
        if not token or (bridge.mock_mode and os.getenv("COREIOT_ALLOW_SIMULATION") != "true"):
            return None
        gateway = cls(bridge)
        gateway.client.username_pw_set(token)
        tls_enabled = os.getenv("COREIOT_TLS", "true").lower() == "true"
        if tls_enabled:
            gateway.client.tls_set(ca_certs=os.getenv("COREIOT_CA_FILE") or None)
        elif os.getenv("COREIOT_ALLOW_PLAINTEXT") != "true":
            raise ValueError("CoreIOT plaintext requires COREIOT_ALLOW_PLAINTEXT=true")
        gateway.client.connect_async(
            os.getenv("COREIOT_HOST", "app.coreiot.io"),
            int(os.getenv("COREIOT_MQTT_PORT", "8883" if tls_enabled else "1883")),
            keepalive=30,
        )
        return gateway

    async def start(self):
        self.loop = asyncio.get_running_loop()
        self.client.loop_start()
        self.tasks = [asyncio.create_task(self._run()), asyncio.create_task(self._rpc_worker())]

    async def stop(self):
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        if self.connected:
            for name in self.announced:
                self.publish(PREFIX + "disconnect", {"device": name})
        self.client.disconnect()
        await asyncio.to_thread(self.client.loop_stop)
        self._set_connected(False)

    def _on_connect(self, client, userdata, flags, reason, properties):
        if not reason.is_failure:
            client.subscribe(RPC, qos=1)
        self.loop.call_soon_threadsafe(self._set_connected, not reason.is_failure)

    def _on_disconnect(self, _client, _userdata, _flags, _reason, _properties):
        self.loop.call_soon_threadsafe(self._set_connected, False)

    def _set_connected(self, connected):
        self.connected = connected
        self.generation += 1
        while not self.inbox.empty():
            self.inbox.get_nowait()
        self.announced.clear()
        self.states.clear()
        self.next_health = 0.0

    def _on_message(self, _client, _userdata, message):
        if message.topic == RPC and len(message.payload) <= 4096 and not message.retain:
            self.loop.call_soon_threadsafe(self._enqueue_rpc, message.payload)

    def _enqueue_rpc(self, payload):
        if not self.connected:
            return
        if self.inbox.full():
            self.dropped += 1
        else:
            self.inbox.put_nowait((self.generation, payload))

    async def _rpc_worker(self):
        while True:
            generation, payload = await self.inbox.get()
            if self.connected and generation == self.generation:
                reply = await execute_rpc(self.bridge, payload)
                if reply and self.connected and generation == self.generation:
                    self.publish(RPC, reply)

    def publish(self, topic, data):
        return self.client.publish(topic, json.dumps(data, separators=(",", ":")), qos=1)

    def add_values(self, node, values, timestamp):
        if len(self.buffer) == self.buffer.maxlen:
            self.dropped += 1
        self.buffer.append((node, {"ts": timestamp, "values": values}))

    def telemetry(self, packet):
        values = packet.model_dump(exclude={"room", "node_id", "timestamp", "devices"}, exclude_none=True)
        self.add_values(packet.node_id, values, int(packet.timestamp.timestamp() * 1000))

    @staticmethod
    def state_values(room):
        values = {"online": room.online}
        for device, state in room.devices.items():
            if isinstance(state, dict):
                values.update({f"{device}_{field}": value for field, value in state.items()})
            else:
                values[device] = state
        return values

    async def _run(self):
        while True:
            if self.connected:
                try:
                    await self.sync_once()
                except (RuntimeError, OSError, ValueError):
                    logger.exception('CoreIOT sync failed; retrying on the next cycle')
            await asyncio.sleep(0.5)

    async def _accepted(self, topic, value):
        generation = self.generation
        info = self.publish(topic, value)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            return False
        try:
            await asyncio.to_thread(info.wait_for_publish, 1.0)
            return info.is_published() and self.connected and generation == self.generation
        except (RuntimeError, ValueError):
            return False

    async def sync_once(self):
        now = asyncio.get_running_loop().time()
        for room in self.bridge.get_rooms().values():
            name = room.node_id
            if room.online and name not in self.announced:
                if not await self._accepted(PREFIX + "connect", {
                    "device": name, "type": os.getenv("COREIOT_DEVICE_PROFILE", "SmartHomeRoom"),
                }):
                    continue
                self.announced.add(name)
                self.publish(PREFIX + "attributes", {name: {
                    "room": room.room, "node_id": name, "simulation": self.bridge.mock_mode,
                    **({"firmware": room.firmware} if room.firmware else {}),
                }})
            if name not in self.announced:
                continue
            state = self.state_values(room)
            if self.states.get(name) != state and await self._accepted(
                PREFIX + "telemetry", {name: [state]},
            ):
                self.states[name] = state
            if not room.online and await self._accepted(PREFIX + "disconnect", {"device": name}):
                self.announced.discard(name)
                self.states.pop(name, None)
        if self.buffer and self.connected:
            batch = {}
            selected = []
            for entry in tuple(self.buffer):
                if len(selected) >= 32:
                    break
                node, value = entry
                if node in self.announced:
                    selected.append(entry)
                    batch.setdefault(node, []).append(value)
            if batch and await self._accepted(PREFIX + "telemetry", batch):
                for entry in selected:
                    try:
                        self.buffer.remove(entry)
                    except ValueError:
                        pass  # It aged out during the publish.
        if self.connected and now >= self.next_health:
            self.next_health = now + 3.0
            self.publish("v1/devices/me/telemetry", {
                "serial_connected": bool(self.bridge.coordinator),
                "children_online": len(self.announced),
                "offline_buffer": len(self.buffer),
                "buffer_dropped": self.dropped,
                **self.bridge.coordinator,
            })
