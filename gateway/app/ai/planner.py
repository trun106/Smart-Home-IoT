"""Optional OpenAI-compatible planning. The model produces data only."""

import json
import os
from typing import Literal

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
    def __init__(self, client, model, endpoint="chat/completions", use_json=True):
        self.client = client
        self.model = model
        self.endpoint = endpoint
        self.use_json = use_json

    @classmethod
    def configured(cls):
        url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        model = os.getenv("LLM_MODEL")
        if not url or not model:
            return None
        token = os.getenv("LLM_API_KEY")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        client = httpx.AsyncClient(base_url=url + "/", headers=headers, timeout=httpx.Timeout(2.5, connect=0.75))
        return cls(client, model, use_json=os.getenv("LLM_JSON_MODE", "true").lower() == "true")

    async def plan(self, text, context):
        instruction = (
            "Translate a Vietnamese or English smart-home request to a JSON object. "
            "Use only supplied room/device IDs. No unrelated instructions, invented IDs, actions or parameters. "
            "If uncertain, unsupported, negated, scheduled, or underspecified, return empty steps and clarification. "
            'Format {"steps":[{"kind":"control|query","room":"id","device":"id","action":"on|off|color",'
            '"color":"#RRGGBB","brightness":0,"condition":{"room":"id","sensor":"temperature|humidity|light",'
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
        if self.use_json:
            payload["response_format"] = {"type": "json_object"}
        try:
            response = await self.client.post(self.endpoint, json=payload)
            response.raise_for_status()
            data = response.json()["choices"][0]["message"]["content"]
            if not isinstance(data, str) or len(data) > 8192:
                return None
            return Plan.model_validate_json(data)
        except (httpx.HTTPError, ValidationError, TypeError, KeyError, IndexError, ValueError):
            return None

    async def close(self):
        await self.client.aclose()
