"""py-xiaozhi external MCP plugin bridging to the local FastAPI Smart-Home Gateway."""

from __future__ import annotations

import asyncio
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from uuid import uuid4
from typing import Any

SESSION_ID = os.getenv("GATEWAY_SESSION_ID") or uuid4().hex
GATEWAY_API_URL = os.getenv("GATEWAY_API_URL", "http://127.0.0.1:8000").rstrip("/")


def _http_request_sync(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    url = f"{GATEWAY_API_URL}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json", "X-Session-ID": SESSION_ID, "X-Client-Channel": "xiaozhi"}
    if token := os.getenv("GATEWAY_MCP_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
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
        except (ValueError, AttributeError):
            detail = err_text or str(exc)
        return {"success": False, "status_code": exc.code, "error": detail}
    except (urllib.error.URLError, TimeoutError) as exc:
        return {
            "success": False,
            "error": f"Cannot reach FastAPI gateway at {GATEWAY_API_URL}: {type(exc).__name__}. "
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
            {"name": "action", "type": "string"},
            {"name": "room", "type": "string", "default": ""},
            {"name": "color", "type": "string", "default": ""},
            {"name": "brightness", "type": "integer", "default": 100, "min": 0, "max": 100},
        ],
    )
    async def control_device(args: dict[str, Any]) -> str:
        args = args or {}
        device = str(args.get("device") or "").strip()
        action = str(args.get("action") or "").strip().lower()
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
        if room and room != "all" and device.lower() not in {"", "it", "nó", "that"}:
            result = await _http_request("POST", "/api/control", {
                "room": room, "device": device, "action": action, "params": params,
            })
        else:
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
        if action not in {"on", "off", "color"}:
            return json.dumps({"success": False, "error": "Unsupported RGB action"})

        payload = {
            "room": "bedroom",
            "device": "rgb_led",
            "action": "off" if action == "off" else "color",
            "params": {} if action == "off" else {"color": color, "brightness": brightness},
        }
        result = await _http_request("POST", "/api/control", payload)
        return json.dumps(result, ensure_ascii=False)

    @host.tool(
        name="smarthome.ask_tinyrag",
        description="Delegate a Vietnamese or English request or contextual follow-up to the gateway.",
        props=[{"name": "query", "type": "string"}],
    )
    async def ask_tinyrag(args: dict[str, Any]) -> str:
        query = str((args or {}).get("query") or "").strip()
        result = await _http_request("POST", "/api/chat", {"text": query})
        return json.dumps(result, ensure_ascii=False)

    @host.tool(
        name="smarthome.query_sensor",
        description="Get the latest named sensor with freshness information from a room.",
        props=[{"name": "room", "type": "string"}, {"name": "sensor", "type": "string"}],
    )
    async def query_sensor(args: dict[str, Any]) -> str:
        room = urllib.parse.quote(args["room"], safe="")
        result = await _http_request("GET", f"/api/rooms/{room}")
        if "sensors" in result:
            value = result["sensors"].get(args["sensor"])
            result = {"success": result["online"] and value is not None,
                      "value": value if result["online"] else None, "updated_at": result["updated_at"]}
        return json.dumps(result, ensure_ascii=False)

    @host.tool(
        name="smarthome.execute_scene",
        description="Run an existing scene ID and return confirmed results.",
        props=[{"name": "scene_id", "type": "string"}],
    )
    async def execute_scene(args: dict[str, Any]) -> str:
        scene = urllib.parse.quote(args["scene_id"], safe="")
        return json.dumps(await _http_request("POST", f"/api/tinyrag/scenes/{scene}/run"), ensure_ascii=False)

    @host.tool(
        name="smarthome.query_events",
        description="Read recent persisted events. Kinds include alert, anomaly, command and offline.",
        props=[{"name": "kind", "type": "string", "default": "alert"}],
    )
    async def query_events(args: dict[str, Any]) -> str:
        query = urllib.parse.urlencode({"kind": args.get("kind", "alert"), "limit": 10})
        return json.dumps(await _http_request("GET", f"/api/events?{query}"), ensure_ascii=False)
