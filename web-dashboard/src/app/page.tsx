// Main local dashboard view
"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import QrScanner from "@/components/QrScanner";
import RoomCard from "@/components/RoomCard";
import SensorHistory from "@/components/SensorHistory";
import { EnvironmentalPanel, OtaPanel } from "@/components/MaintenancePanels";
import {
  CommandResponse,
  EnvironmentalStatus,
  fetchEnvironment,
  fetchOta,
  fetchEvents,
  fetchHealth,
  GatewayEvent,
  GatewayHttpError,
  hasGatewayToken,
  fetchRooms,
  fetchScenes,
  fetchTinyRagLogs,
  HealthResponse,
  OtaStatus,
  RoomState,
  SceneDefinition,
  runScene,
  sendSmartChat,
  setGatewayToken,
  teachScene,
  TinyRagStatusResponse,
} from "@/lib/api";

export default function DashboardPage() {
  const [rooms, setRooms] = useState<Record<string, RoomState>>({});
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [tinyRag, setTinyRag] = useState<TinyRagStatusResponse | null>(null);
  const [scenes, setScenes] = useState<SceneDefinition[]>([]);
  const [token, setToken] = useState("");
  const [historyRoom, setHistoryRoom] = useState("living_room");
  const [events, setEvents] = useState<GatewayEvent[]>([]);
  const [environment, setEnvironment] = useState<EnvironmentalStatus | null>(null);
  const [ota, setOta] = useState<OtaStatus | null>(null);
  const [eventKind, setEventKind] = useState("alert");
  const [error, setError] = useState<string>("");

  const [chatText, setChatText] = useState("");
  const [chatReply, setChatReply] = useState<CommandResponse | null>(null);
  const [sendingChat, setSendingChat] = useState(false);

  const [sceneName, setSceneName] = useState("");
  const [sceneTriggers, setSceneTriggers] = useState("");
  const [sceneRoom, setSceneRoom] = useState("living_room");
  const [sceneDevice, setSceneDevice] = useState("fan");
  const [sceneAction, setSceneAction] = useState<"on" | "off">("on");
  const [savingScene, setSavingScene] = useState(false);

  const refreshVersion = useRef(0);
  const authRejected = useRef(false);
  const refreshAll = useCallback(async () => {
    const version = ++refreshVersion.current;
    let healthReceived = false;
    try {
      const h = await fetchHealth();
      if (version !== refreshVersion.current) return;
      healthReceived = true;
      setHealth(h);
      if (authRejected.current || (!h.mock_serial && !hasGatewayToken())) {
        setError(authRejected.current ? "Gateway token rejected. Apply a valid token to resume polling."
          : "Enter a gateway token to load rooms and history.");
        return;
      }
      const [r, tr, sc, history, climate, maintenance] = await Promise.all([
        fetchRooms(),
        fetchTinyRagLogs(),
        fetchScenes(),
        fetchEvents(eventKind),
        fetchEnvironment(),
        fetchOta(),
      ]);
      if (version !== refreshVersion.current) return;
      setRooms(r);
      setTinyRag(tr);
      setScenes(sc);
      setEvents(history);
      setEnvironment(climate);
      setOta(maintenance);
      setError("");
    } catch (err) {
      if (version !== refreshVersion.current) return;
      if (!healthReceived) setHealth(null);
      setEnvironment(null);
      setOta(null);
      if (err instanceof GatewayHttpError && err.status === 401) {
        authRejected.current = true;
        setGatewayToken("");
        setRooms({});
        setTinyRag(null);
        setScenes([]);
        setEvents([]);
      }
      setError(
        err instanceof Error
          ? err.message
          : "Cannot reach FastAPI Gateway."
      );
    }
  }, [eventKind]);

  useEffect(() => {
    if (!("switch" in HTMLInputElement.prototype)) {
      document.documentElement.classList.add("no-native-switch");
    }
  }, []);

  useEffect(() => {
    void refreshAll();
    const timer = setInterval(() => {
      void refreshAll();
    }, 2000);
    return () => clearInterval(timer);
  }, [refreshAll]);

  const handleChatSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = chatText.trim();
    if (!trimmed) return;
    setSendingChat(true);
    try {
      const res = await sendSmartChat(trimmed);
      setChatReply(res);
      setChatText("");
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send command");
    } finally {
      setSendingChat(false);
    }
  };

  const handleSceneRun = async (scene: SceneDefinition) => {
    setSendingChat(true);
    try {
      const res = await runScene(scene.id);
      setChatReply(res);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run scene");
    } finally {
      setSendingChat(false);
    }
  };

  const handleTeachScene = async (e: FormEvent) => {
    e.preventDefault();
    if (!sceneName.trim() || !sceneTriggers.trim()) return;
    setSavingScene(true);
    try {
      await teachScene(sceneName.trim(), sceneTriggers.trim(), [
        { room: sceneRoom, device: sceneDevice, action: sceneAction },
      ]);
      setSceneName("");
      setSceneTriggers("");
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to teach scene");
    } finally {
      setSavingScene(false);
    }
  };

  return (
    <main className="dashboard-shell">
      <header className="topbar">
        <div className="topbar-title">
          <h1>Smart-Home IoT Gateway</h1>
          <p>
            Local FastAPI + TinyRAG (FAISS) + XiaoZhi MCP + CoreIoT Sync
          </p>
        </div>

        <div className="topbar-actions">
          <span className="pill">
            <span className={`dot ${health ? "" : "offline"}`} />
            {health
              ? health.mock_serial
                ? "Online • Mock Simulator"
                : health.coordinator?.firmware ? "USB coordinator connected" : "USB coordinator disconnected"
              : "Gateway Offline"}
          </span>

          {tinyRag && (
            <span className="pill">
              FAISS KB: {tinyRag.kb_documents} • Session: {tinyRag.session_turns} • Buffer: {tinyRag.buffer_turns}
            </span>
          )}

          {health?.mock_serial && <QrScanner onProvisioned={() => void refreshAll()} />}
        </div>
      </header>

      <details>
        <summary>Gateway access</summary>
        <form className="chat-bar" onSubmit={(event) => {
          event.preventDefault();
          if (!token.trim()) return;
          setGatewayToken(token.trim());
          authRejected.current = false;
          setToken("");
          setChatReply(null);
          setTinyRag(null);
          setEvents([]);
          setEnvironment(null);
          setOta(null);
          setRooms({});
          setScenes([]);
          void refreshAll();
        }}>
          <input className="chat-input" type="password" value={token} autoComplete="off"
            aria-label="Gateway access token" placeholder="Gateway access token"
            onChange={(event) => setToken(event.target.value)} />
          <button className="btn" type="submit" disabled={!token.trim()}>Apply</button>
          <button className="btn" type="button" onClick={() => {
            setGatewayToken("");
            authRejected.current = false;
            setToken("");
            setChatReply(null);
            setRooms({});
            setScenes([]);
            setEvents([]);
            setEnvironment(null);
            setOta(null);
            setTinyRag(null);
            void refreshAll();
          }}>Sign out</button>
        </form>
      </details>
      {health && <p>CoreIOT {health.coreiot_connected ? "connected" : "offline"}
        {` · Model ${health.llm_configured ? "configured" : "disabled"}`}
        {health.latest_voice_request && ` · Voice request ${new Date(health.latest_voice_request).toLocaleTimeString()}`}
        {health.coordinator?.firmware && ` · Firmware ${health.coordinator.firmware} · Wi-Fi channel ${health.coordinator.channel}`}
      </p>}
      {environment && <EnvironmentalPanel status={environment} />}
      {ota && <OtaPanel status={ota} />}
      <section className="feed-card" aria-label="Recorded events and telemetry history">
        <h2>Event history</h2>
        <select aria-label="Event type" value={eventKind} onChange={event => setEventKind(event.target.value)}>
          <option value="alert">Threshold alerts</option>
          <option value="anomaly">Model events</option>
          <option value="command">Commands</option>
          <option value="offline">Node disconnects</option>
          <option value="online">Node connections</option>
          <option value="telemetry">Sensor history</option>
        </select>
        {eventKind === "telemetry" && <>
          <select aria-label="History room" value={historyRoom} onChange={event => setHistoryRoom(event.target.value)}>
            {Object.values(rooms).map(room => <option key={room.room} value={room.room}>{room.name}</option>)}
          </select>
          <SensorHistory events={events} room={historyRoom} />
        </>}
        {events.length === 0 && <p>No events recorded for this view.</p>}
        {events.length > 0 && <ol className="reasoning-list">
          {events.filter(event => eventKind !== "telemetry" || event.room === historyRoom).map(event => <li key={event.id}>
            <time dateTime={event.timestamp}>{new Date(event.timestamp).toLocaleTimeString()}</time>
            {" · "}{event.room.replaceAll("_", " ")}
            {" · "}{Object.entries(event.data).map(([key, value]) => `${key}: ${String(value)}`).join(" · ")}
          </li>)}
        </ol>}
      </section>
      {error && (
        <div
          style={{
            padding: "0.75rem 1rem",
            borderRadius: "10px",
            background: "rgba(239, 68, 68, 0.14)",
            border: "1px solid rgba(239, 68, 68, 0.35)",
            color: "#fca5a5",
            fontSize: "0.88rem",
          }}
        >
          {error}
        </div>
      )}

      <form className="chat-bar" onSubmit={(e) => void handleChatSubmit(e)}>
        <input
          className="chat-input"
          type="text"
          value={chatText}
          onChange={(e) => setChatText(e.target.value)}
          placeholder='Ask TinyRAG (e.g. "Tao nóng quá", "Tắt nó đi", "Bật hết quạt", "Set bedroom light to blue")'
          aria-label="TinyRAG natural language command"
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={sendingChat}
        >
          {sendingChat ? "Running..." : "Send to TinyRAG"}
        </button>

        {chatReply && (
          <div className="chat-reply">
            <strong>{chatReply.needs_clarification ? "Clarification:" : "Result:"}</strong>{" "}
            {chatReply.message}
            {chatReply.trace?.route && (
              <div className="tiny-meta">
                {chatReply.trace.route} · {chatReply.trace.llm_calls ?? 0} model calls
                {typeof chatReply.trace.timings_ms?.total === "number" &&
                  ` · ${chatReply.trace.timings_ms.total.toFixed(1)} ms`}
              </div>
            )}
          </div>
        )}
      </form>

      <section className="chat-bar" aria-label="FAISS Semantic Scenes">
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: "0.55rem",
            inlineSize: "100%",
          }}
        >
          <strong style={{ fontSize: "0.86rem" }}>FAISS Scenes:</strong>
          {scenes.map((sc) => (
            <button
              key={sc.id}
              type="button"
              className="btn btn-xs"
              disabled={sendingChat}
              title={`Triggers: ${sc.triggers}`}
              onClick={() => void handleSceneRun(sc)}
            >
              {sc.name}
              {sc.custom ? " ★" : ""}
            </button>
          ))}
        </div>

        <details className="sim-details" style={{ inlineSize: "100%" }}>
          <summary>+ Teach Custom Scene to FAISS</summary>
          <form
            onSubmit={(e) => void handleTeachScene(e)}
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: "0.5rem",
              marginBlockStart: "0.6rem",
            }}
          >
            <input
              className="chat-input"
              style={{ flex: "1 1 140px" }}
              type="text"
              placeholder="Scene name (e.g. Party Mode)"
              value={sceneName}
              onChange={(e) => setSceneName(e.target.value)}
            />
            <input
              className="chat-input"
              style={{ flex: "2 1 220px" }}
              type="text"
              placeholder="Voice triggers (e.g. party time, quẩy lên)"
              value={sceneTriggers}
              onChange={(e) => setSceneTriggers(e.target.value)}
            />
            <select
              className="chat-input"
              style={{ flex: "0 1 140px" }}
              value={sceneRoom}
              onChange={(e) => setSceneRoom(e.target.value)}
            >
              {Object.values(rooms).map((r) => (
                <option key={r.room} value={r.room}>
                  {r.name}
                </option>
              ))}
            </select>
            <select
              className="chat-input"
              style={{ flex: "0 1 110px" }}
              value={sceneDevice}
              onChange={(e) => setSceneDevice(e.target.value)}
            >
              <option value="fan">fan</option>
              <option value="led">led</option>
              <option value="rgb_led">rgb_led</option>
            </select>
            <select
              className="chat-input"
              style={{ flex: "0 1 90px" }}
              value={sceneAction}
              onChange={(e) => setSceneAction(e.target.value as "on" | "off")}
            >
              <option value="on">on</option>
              <option value="off">off</option>
            </select>
            <button type="submit" className="btn btn-primary" disabled={savingScene}>
              {savingScene ? "Saving..." : "Save to FAISS"}
            </button>
          </form>
        </details>
      </section>

      <div className="main-grid">
        <section className="rooms-grid" aria-label="Rooms">
          {Object.values(rooms).map((room) => (
            <RoomCard
              key={room.room}
              room={room}
              mockSerial={Boolean(health?.mock_serial)}
              onUpdated={() => void refreshAll()}
            />
          ))}
        </section>

        <aside className="feed-card" aria-label="Assistant execution log">
          <div className="feed-header">
            <h2>Assistant execution log</h2>
            <span style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
              Live (2s)
            </span>
          </div>

          <div className="scrollable-list">
            {!tinyRag || tinyRag.logs.length === 0 ? (
              <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>
                No commands yet. Speak to XiaoZhi, toggle a switch, or send a
                TinyRAG prompt above to inspect route and execution details.
              </div>
            ) : (
              tinyRag.logs.map((entry) => (
                <article key={entry.id} className="log-item">
                  <div className="log-top">
                    <span className="route-badge">{entry.route}</span>
                    <span style={{ color: "var(--muted)", fontSize: "0.72rem" }}>
                      {entry.source}
                    </span>
                  </div>
                  <div>
                    <strong>&ldquo;{entry.query}&rdquo;</strong>
                  </div>
                  <div style={{ color: entry.success ? "#86efac" : "#fde68a" }}>
                    {entry.message}
                  </div>
                  {entry.reasoning.length > 0 && (
                    <ul className="reasoning-list">
                      {entry.reasoning.map((step, i) => (
                        <li key={i}>{step}</li>
                      ))}
                    </ul>
                  )}
                </article>
              ))
            )}
          </div>
        </aside>
      </div>
    </main>
  );
}
