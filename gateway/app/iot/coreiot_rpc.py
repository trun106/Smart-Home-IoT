"""Translate the platform's child-device RPC envelope to a gateway action."""

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, ValidationError

from app.schemas import DeviceAction
from app.services.commands import CommandError


class RpcCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: StrictInt = Field(ge=0)
    method: StrictStr = Field(min_length=1, max_length=48)
    params: StrictBool | dict = Field()


class RpcEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device: StrictStr = Field(min_length=1, max_length=64)
    data: RpcCall


async def execute_rpc(bridge, raw):
    try:
        request = RpcEnvelope.model_validate_json(raw)
    except ValidationError:
        return None
    reply = {"device": request.device, "id": request.data.id}
    try:
        room, cfg = next(
            (room, cfg) for room, cfg in bridge.registry.get("rooms", {}).items()
            if cfg["node_id"] == request.device
        )
        device, capability = next(
            (device, capability) for device, capability in cfg["devices"].items()
            if capability.get("rpc_method") == request.data.method
        )
    except StopIteration:
        return {**reply, "data": {"success": False, "error": "Unknown node or RPC method"}}

    params = request.data.params
    if isinstance(params, bool) or (set(params) == {"on"} and type(params["on"]) is bool):
        on = params if isinstance(params, bool) else params["on"]
        act = DeviceAction(room=room, device=device, action="on" if on else "off")
    elif capability.get("type") == "rgb_light":
        act = DeviceAction(room=room, device=device, action="color", params=params)
    else:
        return {**reply, "data": {"success": False, "error": "Expected a boolean or {on: boolean}"}}

    try:
        ident, state = await bridge.commands.execute(act, f"mqtt:{request.device}:{request.data.id}")
        data = {"success": True, "status": "acknowledged", "command_id": ident, "state": state,
                "confirmation": "simulated" if bridge.mock_mode else "firmware_output"}
    except CommandError as exc:
        data = {"success": False, "status": exc.status, "command_id": exc.command_id, "error": str(exc)}
    return {**reply, "data": data}
