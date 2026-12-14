"""FastMCP server exposing smart home tools to XiaoZhi."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote
from uuid import uuid4

import httpx
from dotenv import load_dotenv

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp < 2.0
    from mcp.server.fastmcp import FastMCP  # type: ignore[no-redef]

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

GATEWAY_API_URL = os.getenv("GATEWAY_API_URL", "http://127.0.0.1:8000").rstrip("/")

mcp = FastMCP("SmartHomeGateway")

# Optional ASGI transport override for unit tests
_TEST_TRANSPORT: httpx.AsyncBaseTransport | None = None


SESSION_ID = os.getenv("GATEWAY_SESSION_ID") or uuid4().hex


def _build_client() -> httpx.AsyncClient:
    headers = {"X-Session-ID": SESSION_ID}
    if token := os.getenv("GATEWAY_MCP_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    if _TEST_TRANSPORT is not None:
        # Legacy simulator tools and HTTP integration tests share the loopback test session.
        return httpx.AsyncClient(transport=_TEST_TRANSPORT, base_url="http://testserver", timeout=8.0)
    return httpx.AsyncClient(base_url=GATEWAY_API_URL, headers=headers, timeout=8.0)


async def gateway_call(method, endpoint, payload=None):
    try:
        async with _build_client() as client:
            response = await client.request(method, endpoint, json=payload)
            data = response.json()
            if response.is_error:
                return {"success": False, "error": data.get("detail", "Gateway request failed")}
            return data if isinstance(data, dict) and "success" in data else {"success": True, "data": data}
    except (httpx.HTTPError, ValueError):
        return {"success": False, "error": "Gateway unavailable or response timed out"}


@mcp.tool()
async def get_home_status(room: Optional[str] = None) -> dict[str, Any]:
    """Get real-time temperature (°C), humidity (%), PIR motion occupancy, light level,
    and device states (fan, led, rgb_led) for all rooms or a specific room.

    Args:
        room: Optional room name or alias (e.g., "living_room", "bedroom", "phòng khách", "phòng ngủ").
              If omitted, returns telemetry and device states for all rooms.
    """
    endpoint = f"/api/rooms/{quote(room, safe='')}" if room else "/api/rooms"
    return await gateway_call("GET", endpoint)

@mcp.tool()
async def control_smart_device(
    action: str,
    device: str = "",
    room: Optional[str] = None,
    color: Optional[str] = None,
    brightness: int = 100,
) -> dict[str, Any]:
    """Control a smart home device (fan, led, rgb_led) in any room or across all rooms.

    IMPORTANT:
    - `room` is OPTIONAL. If the user expresses discomfort or gives an ambiguous command
      without naming a room (e.g., "Tao nóng quá", "I'm hot", "Bật quạt lên"), leave `room=None`
      so the gateway resolves the target room automatically using PIR motion, DHT20 temperature,
      and TinyRAG FAISS memory.
    - Pass `room="all"` for multi-room commands like "turn off all lights" or "bật hết quạt".
    - Pass `device=""` or `device="it"` for pronoun follow-ups like "turn it off" or "tắt nó đi".
    If the gateway returns `needs_clarification=True`, ask the user which room they mean.

    Args:
        device: Device type/alias ("fan", "led", "rgb_led", "quạt", "đèn") or ""/"it" for follow-ups.
        action: Action to perform ("on", "off", or "color").
        room: Optional room name/alias ("living_room", "bedroom", "phòng khách", "phòng ngủ", or "all").
        color: Optional color name or hex code when controlling an RGB LED.
        brightness: Optional brightness percentage (0-100) for RGB LED.
    """
    params: dict[str, Any] = {}
    if color is not None:
        params["color"] = color
        params["brightness"] = brightness

    intent_type = "comfort" if (room is None and device.lower() in {"fan", "quạt", "quat"} and action == "on") else "control"
    payload = {
        "intent_type": intent_type,
        "device": device.strip() or None,
        "action": action,
        "room": room,
        "parameters": params,
    }

    if room and room != "all" and device.strip() and device.strip().lower() not in {"it", "nó", "that"}:
        return await gateway_call("POST", "/api/control", {
            "room": room, "device": device, "action": action, "params": params,
        })
    return await gateway_call("POST", "/api/smart-command", payload)

@mcp.tool()
async def ask_tinyrag(query: str) -> dict[str, Any]:
    """Send a Vietnamese or English request, including contextual follow-ups."""
    return await gateway_call("POST", "/api/chat", {"text": query})

@mcp.tool()
async def set_bedroom_rgb_light(
    color: str,
    brightness: int = 100,
    action: str = "color",
) -> dict[str, Any]:
    """Control the Bedroom NeoPixel RGB LED light (color, brightness, or turn off).

    Args:
        color: Color name in English/Vietnamese (e.g., "warm", "blue", "red", "purple",
               "xanh dương", "đỏ", "vàng ấm") or hex "#RRGGBB".
        brightness: Brightness percentage from 0 to 100 (default 100).
        action: "color" (or "on") to turn on with color, or "off" to turn off.
    """
    payload = {
        "room": "bedroom",
        "device": "rgb_led",
        "action": "off" if action == "off" else "color",
        "params": {"color": color, "brightness": brightness},
    }
    async with _build_client() as client:
        resp = await client.post("/api/control", json=payload)
        if resp.status_code >= 400:
            return {"success": False, "error": resp.json().get("detail", resp.text)}
        return resp.json()

@mcp.tool()
async def get_room_status(room: str) -> dict[str, Any]:
    """Read telemetry, online status and last confirmed outputs for a room."""
    return await get_home_status(room)


@mcp.tool()
async def get_device_status(room: str, device: str) -> dict[str, Any]:
    """Read a configured device's last confirmed output and room connectivity."""
    reply = await get_home_status(room)
    if not reply["success"]:
        return reply
    status = reply["data"]
    if device not in status["devices"]:
        return {"success": False, "error": "No confirmed state for that device"}
    return {"success": True, "online": status["online"], "state": status["devices"][device]}


@mcp.tool()
async def query_sensor(room: str, sensor: str) -> dict[str, Any]:
    """Read a named room sensor and report when data is offline or missing."""
    reply = await get_home_status(room)
    if not reply["success"]:
        return reply
    status = reply["data"]
    value = status["sensors"].get(sensor)
    if not status["online"] or value is None:
        return {"success": False, "error": "Sensor value is unavailable"}
    return {"success": True, "value": value, "updated_at": status["updated_at"]}


@mcp.tool()
async def control_device_group(device: str, action: str) -> dict[str, Any]:
    """Send an explicit action to all rooms containing the given device."""
    return await control_smart_device(action=action, device=device, room="all")


@mcp.tool()
async def execute_scene(scene_id: str) -> dict[str, Any]:
    """Run a saved scene and return the status of each command."""
    return await gateway_call("POST", f"/api/tinyrag/scenes/{quote(scene_id, safe='')}/run")


@mcp.tool()
async def query_recent_events(kind: str = "alert", limit: int = 10) -> dict[str, Any]:
    """Read persisted events such as alert, anomaly, command, offline or online."""
    return await gateway_call("GET", f"/api/events?kind={quote(kind, safe='')}&limit={limit}")


if __name__ == "__main__":
    mcp.run()
