"""Optional OpenAI-compatible planning. The model produces data only."""

import asyncio
import json
import math
import os
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.schemas import DeviceAction


class Condition(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    room: str
    sensor: Literal["temperature", "humidity", "light"]
    op: Literal["gt", "lt"]
    value: float = Field(allow_inf_nan=False)


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["control", "query"]
    room: str
    device: str | None = None
    action: Literal["on", "off", "color"] | None = None
    color: str | None = None
    brightness: int | None = Field(default=None, ge=0, le=100)
    sensor: Literal["temperature", "humidity", "light", "motion"] | None = None
    aggregate: Literal["max"] | None = None
    condition: Condition | None = None

    def as_action(self):
        if not self.device or not self.action:
            raise ValueError("Control steps need device and action")
        params = {key: value for key in ("color", "brightness") if (value := getattr(self, key)) is not None}
        return DeviceAction(room=self.room, device=self.device, action=self.action, params=params)


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    steps: list[Step] = Field(default_factory=list, max_length=8)
    clarification: str = Field(default="", max_length=200)


class Planner:
    def __init__(self, client, model, endpoint="chat/completions", use_json=True, tool_mode=False, timeout=2.5):
        self.client = client
        self.model = model
        self.endpoint = endpoint
        self.use_json = use_json
        self.tool_mode = tool_mode
        self.timeout = timeout

    @classmethod
    def configured(cls):
        url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        model = os.getenv("LLM_MODEL")
        if not url or not model:
            return None
        parsed = urlsplit(url)
        if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or (
            parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"})
        ):
            raise ValueError("LLM_BASE_URL requires HTTPS or an HTTP loopback model")
        timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "2.5"))
        if not math.isfinite(timeout) or not 0.5 <= timeout <= 5:
            raise ValueError("LLM_TIMEOUT_SECONDS must be between 0.5 and 5")
        output_mode = os.getenv("LLM_OUTPUT_MODE", "json").lower()
        if output_mode not in {"json", "tool"}:
            raise ValueError("LLM_OUTPUT_MODE must be json or tool")
        token = os.getenv("LLM_API_KEY")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        client = httpx.AsyncClient(base_url=url + "/", headers=headers, timeout=httpx.Timeout(timeout, connect=0.5),
                                   limits=httpx.Limits(max_connections=8, max_keepalive_connections=4))
        return cls(client, model, use_json=os.getenv("LLM_JSON_MODE", "true").lower() == "true",
                   tool_mode=output_mode == "tool", timeout=timeout)

    async def plan(self, text, context):
        instruction = (
            "Translate a Vietnamese or English smart-home request to a JSON object. "
            "Use only supplied room/device IDs. Preserve every grounded step, its parameters and its order. "
            "No unrelated instructions, invented IDs, actions or parameters. "
            "If uncertain, unsupported, negated, scheduled, or underspecified, return empty steps and clarification. "
            'Format {"steps":[{"kind":"control|query","room":"id","device":"id","action":"on|off|color",'
            '"color":"#RRGGBB","brightness":0,"sensor":"temperature|humidity|light|motion","aggregate":"max",'
            '"condition":{"room":"id","sensor":"temperature|humidity|light",'
            '"op":"gt|lt","value":0}}],"clarification":""}. Omit optional fields when unused. '
            "The condition is evaluated once against current sensor readings. No future automation."
        )
        payload = {
            "model": self.model, "temperature": 0, "max_tokens": 520,
            "messages": [
                {"role": "system", "content": instruction},
                {"role": "user", "content": json.dumps({"context": context, "request": text}, ensure_ascii=False)},
            ],
        }
        if self.tool_mode:
            payload["tools"] = [{"type": "function", "function": {
                "name": "propose_home_plan", "description": "Return a declarative plan for validation.",
                "parameters": Plan.model_json_schema(),
            }}]
            payload["tool_choice"] = {"type": "function", "function": {"name": "propose_home_plan"}}
        elif self.use_json:
            payload["response_format"] = {"type": "json_object"}
        try:
            message = await asyncio.wait_for(self._completion(payload), self.timeout)
            if self.tool_mode:
                calls = message["tool_calls"]
                if len(calls) != 1 or calls[0]["function"]["name"] != "propose_home_plan":
                    return None
                data = calls[0]["function"]["arguments"]
            else:
                data = message["content"]
            if not isinstance(data, str) or len(data) > 8192:
                return None
            return Plan.model_validate_json(data)
        except (asyncio.TimeoutError, httpx.HTTPError, ValidationError, TypeError, KeyError, IndexError, ValueError):
            return None

    async def _completion(self, payload):
        body = bytearray()
        async with self.client.stream("POST", self.endpoint, json=payload) as response:
            response.raise_for_status()
            async for chunk in response.aiter_bytes(chunk_size=8192):
                if len(body) + len(chunk) > 65536:
                    raise ValueError("Provider response exceeded 64 KiB")
                body.extend(chunk)
        return json.loads(body)["choices"][0]["message"]

    async def close(self):
        await self.client.aclose()
