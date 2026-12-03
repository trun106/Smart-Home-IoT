"""py-xiaozhi external MCP plugin bridging to the local FastAPI Smart-Home Gateway."""

from __future__ import annotations

import asyncio
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

GATEWAY_API_URL = os.getenv("GATEWAY_API_URL", "http://127.0.0.1:8000").rstrip("/")


def _http_request_sync(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    url = f"{GATEWAY_API_URL}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {"success": True}
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="ignore")
        try:
            detail = json.loads(err_text).get("detail", err_text)
        except Exception:
            detail = err_text or str(exc)
        return {"success": False, "status_code": exc.code, "error": detail}
    except urllib.error.URLError as exc:
        return {
            "success": False,
            "error": f"Cannot reach FastAPI gateway at {GATEWAY_API_URL}: {exc.reason}. "
            "Make sure uvicorn app.main:app is running on port 8000.",
        }


async def _http_request(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    return await asyncio.to_thread(_http_request_sync, method, path, body)


def register(host: Any) -> None:
    """Register Smart-Home Gateway tools with py-xiaozhi McpHost."""

    @host.tool(
        name="smarthome.get_status",
        description=(
            "Get real-time temperature (°C), humidity (%), PIR motion occupancy, light level, "
            "and device states (fan, led, rgb_led) for all rooms or a specific room. "
            "Leave room empty ('') to get all rooms."
        ),
        props=[{"name": "room", "type": "string", "default": ""}],
    )
    async def get_status(args: dict[str, Any]) -> str:
        room = str((args or {}).get("room") or "").strip()
        if room:
            path = f"/api/rooms/{urllib.parse.quote(room, safe='')}"
        else:
            path = "/api/rooms"
        result = await _http_request("GET", path)
        return json.dumps(result, ensure_ascii=False)

    @host.tool(
        name="smarthome.control_device",
        description=(
            "Control a smart home device (fan, led, rgb_led) in any room or all rooms. "
            "IMPORTANT: leave room empty ('') when the user expresses discomfort or omits the room "
            "(e.g., 'Tao nóng quá', 'I am hot', 'Bật quạt lên') so the gateway resolves the room "
            "automatically using PIR motion, DHT20 temperature, and TinyRAG FAISS memory. "
            "Pass room='all' for multi-room commands ('turn off all lights', 'bật hết quạt'). "
            "Pass device='it' or '' for pronoun follow-ups ('turn it off', 'tắt nó đi'). "
            "If the response has needs_clarification=true, ask the user which room they mean."
        ),
        props=[
            {"name": "device", "type": "string", "default": "it"},
            {"name": "action", "type": "string", "default": "on"},
            {"name": "room", "type": "string", "default": ""},
            {"name": "color", "type": "string", "default": ""},
            {"name": "brightness", "type": "integer", "default": 100, "min": 0, "max": 100},
        ],
    )
    async def control_device(args: dict[str, Any]) -> str:
        args = args or {}
        device = str(args.get("device") or "").strip()
        action = str(args.get("action") or "on").strip().lower()
        room = str(args.get("room") or "").strip() or None
        color = str(args.get("color") or "").strip() or None
        brightness = int(args.get("brightness") if args.get("brightness") is not None else 100)

        params: dict[str, Any] = {}
        if color is not None:
            params["color"] = color
            params["brightness"] = brightness

        intent_type = (
            "comfort"
            if (room is None and device.lower() in {"fan", "quạt", "quat"} and action == "on")
            else "control"
        )
        payload = {
            "intent_type": intent_type,
            "device": device,
            "action": action,
            "room": room,
            "parameters": params,
        }
        result = await _http_request("POST", "/api/smart-command", payload)
        return json.dumps(result, ensure_ascii=False)

    @host.tool(
        name="smarthome.set_bedroom_rgb",
        description=(
            "Control the Bedroom NeoPixel RGB LED light (color, brightness, or turn off). "
            "Color can be English/Vietnamese ('warm', 'blue', 'red', 'purple', 'xanh dương', "
            "'đỏ', 'vàng ấm') or hex '#RRGGBB'. Action can be 'color' or 'off'."
        ),
        props=[
            {"name": "color", "type": "string"},
            {"name": "brightness", "type": "integer", "default": 100, "min": 0, "max": 100},
            {"name": "action", "type": "string", "default": "color"},
        ],
    )
    async def set_bedroom_rgb(args: dict[str, Any]) -> str:
        args = args or {}
        color = str(args.get("color") or "#FFFFFF").strip()
        brightness = int(args.get("brightness") if args.get("brightness") is not None else 100)
        action = str(args.get("action") or "color").strip().lower()

        payload = {
            "room": "bedroom",
            "device": "rgb_led",
            "action": "off" if action == "off" else "color",
            "params": {"color": color, "brightness": brightness},
        }
        result = await _http_request("POST", "/api/control", payload)
        return json.dumps(result, ensure_ascii=False)

    @host.tool(
        name="smarthome.ask_tinyrag",
        description=(
            "ALWAYS call this tool for: (1) pronoun follow-ups or undo ('turn it off', 'tắt nó đi', "
            "'undo', 'hoàn tác')—because the user may have toggled a device on the web dashboard; "
            "(2) household scenes/modes ('sleep mode', 'movie mode', 'study mode', 'đi ngủ', 'xem phim', "
            "or custom user-taught scenes stored in FAISS); (3) comfort/ambiguous requests ('I am hot', 'tao nóng quá')."
        ),
        props=[{"name": "query", "type": "string"}],
    )
    async def ask_tinyrag(args: dict[str, Any]) -> str:
        query = str((args or {}).get("query") or "").strip()
        result = await _http_request("POST", "/api/chat", {"text": query})
        return json.dumps(result, ensure_ascii=False)
