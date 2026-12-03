"""FastMCP server exposing smart home tools to XiaoZhi."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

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


def _build_client() -> httpx.AsyncClient:
    if _TEST_TRANSPORT is not None:
        return httpx.AsyncClient(transport=_TEST_TRANSPORT, base_url="http://testserver", timeout=10.0)
    return httpx.AsyncClient(base_url=GATEWAY_API_URL, timeout=10.0)


@mcp.tool()
async def get_home_status(room: Optional[str] = None) -> dict[str, Any]:
    """Get real-time temperature (°C), humidity (%), PIR motion occupancy, light level,
    and device states (fan, led, rgb_led) for all rooms or a specific room.

    Args:
        room: Optional room name or alias (e.g., "living_room", "bedroom", "phòng khách", "phòng ngủ").
              If omitted, returns telemetry and device states for all rooms.
    """
    async with _build_client() as client:
        endpoint = f"/api/rooms/{room}" if room else "/api/rooms"
        resp = await client.get(endpoint)
        if resp.status_code == 404:
            return {"success": False, "error": resp.json().get("detail", "Room not found")}
        resp.raise_for_status()
        return {"success": True, "data": resp.json()}


@mcp.tool()
async def control_smart_device(
    device: str = "",
    action: str = "on",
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

    async with _build_client() as client:
        resp = await client.post("/api/smart-command", json=payload)
        if resp.status_code >= 400:
            return {"success": False, "error": resp.json().get("detail", resp.text)}
        return resp.json()


@mcp.tool()
async def ask_tinyrag(query: str) -> dict[str, Any]:
    """Forward a raw natural-language command or scene request directly to TinyRAG (FAISS + Buffer Window).

    Use this tool whenever the user says:
    - Pronoun follow-ups or undo ('turn it off', 'tắt nó đi', 'undo', 'hoàn tác')—especially
      if the user toggled a device on the web dashboard outside this chat.
    - Household scenes/modes ('sleep mode', 'movie mode', 'study mode', 'đi ngủ', 'xem phim',
      'party time', or any custom user-taught scene).
    - Comfort or ambiguous requests ('I am hot', 'tao nóng quá').
    """
    async with _build_client() as client:
        resp = await client.post("/api/chat", json={"text": query})
        if resp.status_code >= 400:
            return {"success": False, "error": resp.json().get("detail", resp.text)}
        return resp.json()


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


if __name__ == "__main__":
    mcp.run()
