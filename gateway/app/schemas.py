"""Pydantic validation models (commands, telemetry, QR payload)."""

from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class SensorData(BaseModel):
    """Latest sensor readings for a room node (supports arbitrary extra sensors)."""

    model_config = ConfigDict(extra="allow")

    temperature: Optional[float] = Field(default=None, description="Temperature in Celsius (DHT20)")
    humidity: Optional[float] = Field(default=None, description="Relative humidity in % (DHT20)")
    motion: Optional[bool] = Field(default=None, description="PIR occupancy status")
    light: Optional[int] = Field(default=None, description="Ambient light level")


class RgbLedState(BaseModel):
    """State of a NeoPixel RGB LED."""

    on: bool = False
    color: str = "#FFFFFF"
    brightness: int = Field(default=100, ge=0, le=100)


class TelemetryPayload(BaseModel):
    """Incoming JSON telemetry packet from ESP32 Serial or Simulator."""

    model_config = ConfigDict(extra="allow")

    node_id: str
    room: str
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    motion: Optional[bool] = None
    light: Optional[int] = None
    devices: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)


class UserIntent(BaseModel):
    """Structured intent extracted from natural-language input."""

    intent_type: Literal["control", "comfort", "query"] = "control"
    device: Optional[str] = None
    action: Optional[str] = None
    room: Optional[str] = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    raw_text: Optional[str] = None


class DeviceAction(BaseModel):
    """Validated actuation command dispatched to a room node."""

    room: str
    device: str
    action: Literal["on", "off", "color"]
    params: dict[str, Any] = Field(default_factory=dict)
    rpc_method: Optional[str] = None
    reason: Optional[str] = None


class CommandResponse(BaseModel):
    """Gateway response after executing or clarifying a command."""

    success: bool
    needs_clarification: bool = False
    message: str
    room: Optional[str] = None
    device: Optional[str] = None
    state: Any = None
    reasoning: list[str] = Field(default_factory=list)


class RoomState(BaseModel):
    """Live state of a room node tracked by the gateway."""

    room: str
    name: str
    node_id: str
    online: bool = True
    sensors: SensorData = Field(default_factory=SensorData)
    devices: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=utc_now)


class MockSensorUpdate(BaseModel):
    """Partial sensor update for simulator scenario testing."""

    model_config = ConfigDict(extra="allow")

    temperature: Optional[float] = None
    humidity: Optional[float] = None
    motion: Optional[bool] = None
    light: Optional[int] = None


class QrProvisionPayload(BaseModel):
    """Payload scanned from a hardware node QR code for auto-provisioning."""

    node_id: str
    mac_address: str
    room: str
    name: Optional[str] = None
    sensors: list[str] = Field(default_factory=list)
    devices: dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    """Free-form natural-language request from the local dashboard or test client."""

    text: str


class TinyRagLogEntry(BaseModel):
    """Recorded TinyRAG reasoning & execution trace for dashboard observability."""

    id: str
    timestamp: datetime = Field(default_factory=utc_now)
    source: str
    query: str
    route: str
    success: bool
    message: str
    room: Optional[str] = None
    device: Optional[str] = None
    state: Any = None
    reasoning: list[str] = Field(default_factory=list)


class TinyRagStatusResponse(BaseModel):
    """Current TinyRAG memory counts and recent reasoning logs."""

    kb_documents: int
    session_turns: int
    buffer_turns: int
    logs: list[TinyRagLogEntry] = Field(default_factory=list)


class SceneAction(BaseModel):
    """Single device action within a FAISS-indexed smart home scene."""

    room: str
    device: str
    action: Literal["on", "off", "color"]
    params: dict[str, Any] = Field(default_factory=dict)


class SceneDefinition(BaseModel):
    """A semantic scene stored in Knowledge Base FAISS."""

    id: str
    name: str
    triggers: str
    actions: list[SceneAction]
    custom: bool = False


class CreateSceneRequest(BaseModel):
    """Request payload to teach TinyRAG a new custom scene."""

    name: str
    triggers: str
    actions: list[SceneAction]
