// HTTP client for FastAPI Gateway endpoints

export const GATEWAY_URL = (
  process.env.NEXT_PUBLIC_GATEWAY_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

export interface SensorData {
  temperature: number | null;
  humidity: number | null;
  motion: boolean | null;
  light: number | null;
  [key: string]: number | boolean | string | null | undefined;
}

export interface RgbLedState {
  on: boolean;
  color: string;
  brightness: number;
}

export interface RoomState {
  room: string;
  name: string;
  node_id: string;
  online: boolean;
  sensors: SensorData;
  devices: Record<string, boolean | RgbLedState>;
  updated_at: string | null;
}

export interface HealthResponse {
  status: string;
  mock_serial: boolean;
  coordinator: { firmware?: string; channel?: number; rx_drop?: number };
  coreiot_connected: boolean;
  llm_configured: boolean;
  latest_voice_request: string | null;
  telemetry_fresh_seconds: number;
  rooms: string[];
}

type Score = { timestamp: string; score: number; anomaly: boolean };
type Metrics = { accuracy: number | null; precision: number | null; recall: number | null; f1: number | null };

export interface EnvironmentalRoom {
  model_status: "DEPLOYED" | "INVALID_MODEL" | "NOT_TRAINED";
  metadata: { model_id: string; stage: string; samples: number; trained_at?: string; cutoff: number;
    provenance: string; evaluation?: { pointwise: Metrics; hysteresis: Metrics } } | null;
  input_status: string;
  temperature: number | null;
  humidity: number | null;
  sampled_at: string | null;
  latest: Score | null;
  history: Score[];
}

export interface EnvironmentalStatus {
  mode: "hardware" | "simulator";
  rooms: Record<string, EnvironmentalRoom>;
  events: GatewayEvent[];
}

export interface OtaStatus {
  coordinator: { firmware?: string; boot?: number; ota_configured?: boolean; ota_state?: string;
    ota_progress?: number; ota_target?: string; ota_error?: string;
    ota_started_uptime_ms?: number; ota_finished_uptime_ms?: number; ota_rooms?: Record<string, boolean> };
  history: GatewayEvent[];
}

export const fetchEnvironment = () => apiJson<EnvironmentalStatus>("/api/environment");
export const fetchOta = () => apiJson<OtaStatus>("/api/ota");

export interface CommandResponse {
  trace?: { route?: string; llm_calls?: number; timings_ms?: Record<string, number> };
  success: boolean;
  needs_clarification: boolean;
  message: string;
  room: string | null;
  device: string | null;
  state: unknown;
  reasoning: string[];
  command_id?: string | null;
  status?: string | null;
  confirmation?: "simulated" | "firmware_output" | null;
}

export interface TinyRagLogEntry {
  id: string;
  timestamp: string;
  source: string;
  query: string;
  route: string;
  success: boolean;
  message: string;
  room: string | null;
  device: string | null;
  state: unknown;
  reasoning: string[];
}

export interface TinyRagStatusResponse {
  kb_documents: number;
  session_turns: number;
  buffer_turns: number;
  logs: TinyRagLogEntry[];
}

export interface QrProvisionPayload {
  node_id: string;
  mac_address: string;
  room: string;
  name?: string;
  sensors?: string[];
  devices?: Record<string, unknown>;
}

export interface SceneAction {
  room: string;
  device: string;
  action: "on" | "off" | "color";
  params?: Record<string, unknown>;
}

export interface SceneDefinition {
  id: string;
  name: string;
  triggers: string;
  actions: SceneAction[];
  custom: boolean;
}

let gatewayToken = "";
let sessionId = "";
const gatewayTokenKey = "smarthome.gateway-token";
const sessionKey = "smarthome.conversation-id";

function newIdentifier() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), value =>
    value.toString(16).padStart(2, "0")
  ).join("");
}

export function setGatewayToken(token: string) {
  gatewayToken = token.trim();
  if (!gatewayToken) {
    window.sessionStorage.removeItem(gatewayTokenKey);
  } else {
    window.sessionStorage.setItem(gatewayTokenKey, gatewayToken);
  }
  sessionId = newIdentifier();
  window.sessionStorage.setItem(sessionKey, sessionId);
}

export function hasGatewayToken() {
  gatewayToken ||= window.sessionStorage.getItem(gatewayTokenKey) ?? "";
  return Boolean(gatewayToken);
}

export class GatewayHttpError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  hasGatewayToken();
  if (!sessionId) {
    sessionId = window.sessionStorage.getItem(sessionKey) || newIdentifier();
    window.sessionStorage.setItem(sessionKey, sessionId);
  }
  const res = await fetch(`${GATEWAY_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Session-ID": sessionId,
      ...(gatewayToken && path.startsWith("/api/") ? { Authorization: `Bearer ${gatewayToken}` } : {}),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new GatewayHttpError(res.status, res.status === 401 ? "Gateway token missing or invalid."
      : res.status === 403 ? "Gateway token does not have permission for this operation."
      : errText || `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiJson<HealthResponse>("/health");
}

export function fetchRooms(): Promise<Record<string, RoomState>> {
  return apiJson<Record<string, RoomState>>("/api/rooms");
}

export function controlDevice(
  room: string,
  device: string,
  action: "on" | "off" | "color",
  params: Record<string, unknown> = {}
): Promise<CommandResponse> {
  return apiJson<CommandResponse>("/api/control", {
    method: "POST",
    headers: { "Idempotency-Key": newIdentifier() },
    body: JSON.stringify({ room, device, action, params }),
  });
}

export function sendSmartChat(text: string): Promise<CommandResponse> {
  return apiJson<CommandResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

export function updateMockSensors(
  room: string,
  update: Partial<SensorData>
): Promise<RoomState> {
  return apiJson<RoomState>(`/api/mock/sensors/${encodeURIComponent(room)}`, {
    method: "POST",
    body: JSON.stringify(update),
  });
}

export function provisionQrNode(payload: QrProvisionPayload): Promise<RoomState> {
  return apiJson<RoomState>("/api/nodes/provision", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchTinyRagLogs(): Promise<TinyRagStatusResponse> {
  return apiJson<TinyRagStatusResponse>("/api/tinyrag/logs");
}

export function fetchScenes(): Promise<SceneDefinition[]> {
  return apiJson<SceneDefinition[]>("/api/tinyrag/scenes");
}

export function teachScene(
  name: string,
  triggers: string,
  actions: SceneAction[]
): Promise<SceneDefinition> {
  return apiJson<SceneDefinition>("/api/tinyrag/scenes", {
    method: "POST",
    body: JSON.stringify({ name, triggers, actions }),
  });
}

export interface GatewayEvent {
  id: number;
  timestamp: string;
  kind: string;
  room: string;
  data: Record<string, unknown>;
}

export function fetchEvents(kind: string): Promise<GatewayEvent[]> {
  return apiJson<GatewayEvent[]>(`/api/events?limit=30&kind=${encodeURIComponent(kind)}`);
}

export function runScene(id: string): Promise<CommandResponse> {
  return apiJson<CommandResponse>(`/api/tinyrag/scenes/${encodeURIComponent(id)}/run`, { method: "POST" });
}
