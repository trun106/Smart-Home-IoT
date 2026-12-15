"""Validate actions and track bounded, idempotent execution."""

import asyncio
import logging
import re
from collections import OrderedDict
from time import monotonic
from uuid import uuid4

from app.ai.timing import span
from app.schemas import DeviceAction

logger = logging.getLogger(__name__)


class CommandError(RuntimeError):
    def __init__(self, message, status="failed", command_id=None):
        super().__init__(message)
        self.status = status
        self.command_id = command_id


class DeviceRegistry:
    def __init__(self, config):
        self.config = config

    def room(self, room_id):
        return self.config.get("rooms", {}).get(room_id, {})

    def validate(self, action):
        capability = self.room(action.room).get("devices", {}).get(action.device)
        if capability is None or action.action not in capability["actions"]:
            raise CommandError("Device or action is unsupported")
        params = dict(action.params)
        if action.action == "color":
            color = params.get("color")
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", color):
                raise CommandError("Color must be #RGB or #RRGGBB")
            if len(color) == 4:
                color = "#" + "".join(c * 2 for c in color[1:])
            brightness = params.get("brightness")
            if params.keys() - {"color", "brightness"} or (
                "brightness" in params and (type(brightness) is not int or not 0 <= brightness <= 100)
            ):
                raise CommandError("RGB brightness must be an integer from 0 to 100")
            params["color"] = color.upper()
        elif params:
            raise CommandError("This action takes no parameters")
        return action.model_copy(update={"params": params, "rpc_method": capability.get("rpc_method")})


class CommandService:
    def __init__(self, registry, dispatch, emit):
        self.registry = registry
        self.dispatch = dispatch
        self.emit = emit
        self.pending = {}
        self.completed = OrderedDict()
        self.locks = {}

    async def execute(self, action: DeviceAction, key=None):
        with span("validation"):
            action = self.registry.validate(action)
        if key and key in self.completed and monotonic() - self.completed[key][3] >= 120:
            self.completed.pop(key)
        signature = (action.room, action.device, action.action, action.params)
        if key and key in self.completed:
            previous, result, error, _ = self.completed[key]
            if signature != previous:
                raise CommandError("Idempotency key was already used with a different action")
            if error:
                raise error
            return result
        if key and key in self.pending:
            previous, task = self.pending[key]
            if signature != previous:
                raise CommandError("Idempotency key is in use for a different action")
            return await asyncio.shield(task)
        if len(self.pending) >= 32:
            raise CommandError("Gateway command queue is full")
        command_id = uuid4().hex
        entry = key or command_id
        task = asyncio.create_task(self._run(entry, signature, action, command_id, key))
        self.pending[entry] = (signature, task)
        # Requests can go away while the command completes.
        task.add_done_callback(lambda done: None if done.cancelled() else done.exception())
        return await asyncio.shield(task)

    async def cancel(self):
        tasks = [task for _, task in self.pending.values()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _run(self, entry, signature, action, command_id, key):
        started = monotonic()
        state = None
        error = None
        status = "pending"

        def record():
            self.emit("command", action.room, {
                "command_id": command_id, "correlation_id": key.rsplit(":", 1)[-1] if key else command_id,
                "device": action.device, "action": action.action, "status": status,
                "duration_ms": round((monotonic() - started) * 1000, 3),
            })

        try:
            record()
            lock = self.locks.setdefault((action.room, action.device), asyncio.Lock())
            async with lock:
                if monotonic() - started > 3:
                    raise CommandError("Command expired in queue", "timed_out")
                status = "dispatched"
                record()
                with span("dispatch"):
                    state = await self.dispatch(action, command_id)
            status = "acknowledged"
            return command_id, state
        except asyncio.CancelledError:
            status = "cancelled"
            error = CommandError("Command cancelled during shutdown", status, command_id)
            raise
        except CommandError as exc:
            status = exc.status
            exc.command_id = command_id
            error = exc
            raise
        except Exception as exc:
            status = 'failed'
            logger.exception('Command dispatch failed')
            error = CommandError('Unexpected command transport failure', status, command_id)
            raise error from exc
        finally:
            self.pending.pop(entry, None)
            if key:
                self.completed[key] = (signature, (command_id, state), error, monotonic())
                while len(self.completed) > 512:
                    self.completed.popitem(last=False)
            record()
