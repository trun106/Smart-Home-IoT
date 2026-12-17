// Real-time sensor display and manual control card
"use client";

import { useState } from "react";
import {
  controlDevice,
  RgbLedState,
  RoomState,
  updateMockSensors,
} from "@/lib/api";

interface RoomCardProps {
  room: RoomState;
  mockSerial: boolean;
  freshSeconds?: number;
  onUpdated: () => void;
}

const RGB_PRESETS = [
  { label: "Warm", hex: "#FFD1A3" },
  { label: "White", hex: "#FFFFFF" },
  { label: "Blue", hex: "#0088FF" },
  { label: "Purple", hex: "#AF52DE" },
  { label: "Red", hex: "#FF3B30" },
  { label: "Green", hex: "#34C759" },
];

function isRgbState(val: unknown): val is RgbLedState {
  return typeof val === "object" && val !== null && "color" in val;
}

export default function RoomCard({ room, mockSerial, freshSeconds = 12, onUpdated }: RoomCardProps) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const handleToggle = async (device: string, nextOn: boolean) => {
    setBusy(true);
    try {
      const reply = await controlDevice(room.room, device, nextOn ? "on" : "off");
      setMessage(reply.message);
      onUpdated();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setBusy(false);
    }
  };

  const handleRgbUpdate = async (
    device: string,
    color: string,
    brightness: number
  ) => {
    setBusy(true);
    try {
      const reply = await controlDevice(room.room, device, "color", { color, brightness });
      setMessage(reply.message);
      onUpdated();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setBusy(false);
    }
  };

  const handleSim = async (patch: { temperature?: number; motion?: boolean }) => {
    setBusy(true);
    try {
      await updateMockSensors(room.room, patch);
      onUpdated();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Request failed");
    } finally {
      setBusy(false);
    }
  };

  const telemetryStale = room.updated_at && Date.now() - Date.parse(room.updated_at) > freshSeconds * 1000;
  const { ml_class: mlClass, ml_inference_us: mlMicros } = room.sensors;
  const tinyMlAvailable = room.online && room.updated_at && !telemetryStale &&
    (mlClass === 0 || mlClass === 1) && typeof mlMicros === "number" &&
    Number.isInteger(mlMicros) && mlMicros >= 0;
  return (
    <div className="room-card-wrapper">
      <article className="room-card">
        <header className="room-header">
          <div>
            <h2>{room.name}</h2>
            <div className="room-meta">
              {room.node_id} • {room.online ? "Online" : "Offline"}
            </div>
          </div>
          <span
            className={`motion-badge ${
              room.sensors.motion ? "occupied" : "idle"
            }`}
          >
            PIR: {room.sensors.motion === null ? "Unavailable" : room.sensors.motion ? "Motion detected" : "No motion detected"}
          </span>
        </header>

        <p>{room.updated_at ? `Last telemetry ${new Date(room.updated_at).toLocaleTimeString()}` : "Waiting for telemetry"}</p>
        {telemetryStale && <p>Telemetry is stale.</p>}
        {(busy || message) && <p role="status">{busy ? "Waiting for gateway confirmation…" : message}</p>}
        <section className="sensors-grid" aria-label={`${room.name} sensors`}>
          <div className="sensor-box">
            <div className="sensor-label">Temp (DHT20)</div>
            <div className="sensor-value">
              {room.sensors.temperature !== null
                ? `${room.sensors.temperature.toFixed(1)} °C`
                : "—"}
            </div>
          </div>
          <div className="sensor-box">
            <div className="sensor-label">Humidity</div>
            <div className="sensor-value">
              {room.sensors.humidity !== null
                ? `${room.sensors.humidity.toFixed(0)} %`
                : "—"}
            </div>
          </div>
          {room.sensors.light !== null && (
            <div className="sensor-box">
              <div className="sensor-label">Light</div>
              <div className="sensor-value">{room.sensors.light} ADC</div>
            </div>
          )}
          {Object.entries(room.sensors)
            .filter(
              ([k, v]) =>
                !["temperature", "humidity", "motion", "light", "ml_class", "ml_inference_us"].includes(k) &&
                v !== null &&
                v !== undefined
            )
            .map(([k, v]) => (
              <div key={k} className="sensor-box">
                <div className="sensor-label">{k.replace(/_/g, " ")}</div>
                <div className="sensor-value">
                  {typeof v === "boolean" ? (v ? "Yes" : "No") : String(v)}
                </div>
              </div>
            ))}
          <div className="sensor-box">
            <div className="sensor-label">On-device TinyML</div>
            <div className="sensor-value">
              {tinyMlAvailable ? `${mlClass === 1 ? "Warm" : "Normal"} · ${mlMicros} µs` : "Unavailable"}
            </div>
          </div>
        </section>

        <section className="devices-list" aria-label={`${room.name} devices`}>
          {Object.entries(room.devices).map(([devName, devState]) => {
            if (isRgbState(devState)) {
              return (
                <div key={devName} className="rgb-panel">
                  <label className="switch-label">
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "0.5rem" }}>
                      <span
                        className="rgb-glow"
                        style={{
                          background: devState.on ? devState.color : "#334155",
                          boxShadow: devState.on
                            ? `0 0 10px ${devState.color}`
                            : "none",
                        }}
                      />
                      NeoPixel RGB ({devName})
                    </span>
                    <input
                      type="checkbox"
                      role="switch"
                      checked={devState.on}
                      disabled={busy || !room.online}
                      onChange={(e) => handleToggle(devName, e.target.checked)}
                      {...({ switch: "" } as Record<string, string>)}
                    />
                  </label>

                  <div className="rgb-presets">
                    {RGB_PRESETS.map((preset) => (
                      <button
                        key={preset.hex}
                        type="button"
                        className="color-dot-btn"
                        title={preset.label}
                        aria-label={`Set ${devName} to ${preset.label}`}
                        style={{ backgroundColor: preset.hex }}
                        disabled={busy || !room.online}
                        onClick={() =>
                          handleRgbUpdate(
                            devName,
                            preset.hex,
                            devState.brightness
                          )
                        }
                      />
                    ))}
                    <input
                      type="color"
                      aria-label={`Custom color for ${devName}`}
                      value={devState.color}
                      disabled={busy || !room.online}
                      onChange={(e) =>
                        handleRgbUpdate(
                          devName,
                          e.target.value,
                          devState.brightness
                        )
                      }
                    />
                    <span style={{ marginInlineStart: "auto", fontSize: "0.78rem", color: "var(--muted)" }}>
                      {devState.brightness}%
                    </span>
                  </div>

                  <input
                    type="range"
                    min={0}
                    max={100}
                    value={devState.brightness}
                    aria-label={`${devName} brightness`}
                    disabled={busy || !room.online}
                    onChange={(e) =>
                      handleRgbUpdate(
                        devName,
                        devState.color,
                        Number(e.target.value)
                      )
                    }
                  />
                </div>
              );
            }

            const isOn = Boolean(devState);
            return (
              <div key={devName} className="device-row">
                <label className="switch-label">
                  <span style={{ textTransform: "capitalize" }}>
                    {devName.replace(/_/g, " ")}
                  </span>
                  <input
                    type="checkbox"
                    role="switch"
                    checked={isOn}
                    disabled={busy || !room.online}
                    onChange={(e) => handleToggle(devName, e.target.checked)}
                    {...({ switch: "" } as Record<string, string>)}
                  />
                </label>
              </div>
            );
          })}
        </section>

        {mockSerial && (
          <details className="sim-details">
            <summary>Simulator Quick Triggers</summary>
            <div className="sim-actions">
              <button
                type="button"
                className="btn btn-xs"
                disabled={busy || !room.online}
                onClick={() => handleSim({ temperature: 34.0, motion: true })}
              >
                Hot 34°C + Motion
              </button>
              <button
                type="button"
                className="btn btn-xs"
                disabled={busy || !room.online}
                onClick={() => handleSim({ temperature: 24.0 })}
              >
                Cool 24°C
              </button>
              <button
                type="button"
                className="btn btn-xs"
                disabled={busy || !room.online}
                onClick={() => handleSim({ motion: !room.sensors.motion })}
              >
                Toggle PIR
              </button>
            </div>
          </details>
        )}
      </article>
    </div>
  );
}
