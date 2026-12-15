import type { EnvironmentalRoom, EnvironmentalStatus, OtaStatus } from "@/lib/api";

function number(value: number | null | undefined, digits = 2) {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—";
}

function date(value: string | null | undefined) {
  return value ? new Date(value).toLocaleString() : "—";
}

function ScoreChart({ history, metadata }: EnvironmentalRoom) {
  if (!history.length || !metadata) return null;
  const span = Math.max(1, Date.parse(history.at(-1)!.timestamp) - Date.parse(history[0].timestamp));
  const first = Date.parse(history[0].timestamp);
  const top = Math.max(0.01, metadata.cutoff, ...history.map(point => point.score)) * 1.08;
  const y = (score: number) => 90 - score / top * 78;
  const points = history.map(point => [10 + (Date.parse(point.timestamp) - first) / span * 300, y(point.score)]);
  return <figure className="score-figure">
    <svg viewBox="0 0 320 96" role="img" aria-label="Anomaly score history and learned threshold">
      <line x1="10" x2="310" y1={y(metadata.cutoff)} y2={y(metadata.cutoff)}
        stroke="#f4af6b" strokeDasharray="5 4" />
      <polyline points={points.map(point => point.join(",")).join(" ")} fill="none" stroke="#85d9ee" strokeWidth="2" />
      {points.length === 1 && <circle cx={points[0][0]} cy={points[0][1]} r="3" fill="#85d9ee" />}
    </svg>
    <figcaption>Score in blue · threshold in orange · {history.length} samples</figcaption>
  </figure>;
}

export function EnvironmentalPanel({ status }: { status: EnvironmentalStatus }) {
  return <section className="feed-card" aria-label="Environmental AI">
    <h2>Environmental AI</h2>
    {status.mode === "simulator" && <p>Simulator data</p>}
    <div className="maintenance-grid">
      {Object.entries(status.rooms).map(([room, data]) => {
        const model = data.metadata;
        return <article key={room}>
          <h3>{room === "living_room" ? "Living room" : room === "bedroom" ? "Bedroom" : room}</h3>
          <p><strong>{data.model_status.replaceAll("_", " ")}</strong> · {data.input_status.replaceAll("_", " ")}</p>
          {!model && <p>Only threshold monitoring is active.</p>}
          <dl className="maintenance-values">
            <dt>Temperature</dt><dd>{number(data.temperature, 1)} °C</dd>
            <dt>Humidity</dt><dd>{number(data.humidity, 1)} %RH</dd>
            <dt>Last measurement</dt><dd>{date(data.sampled_at)}</dd>
            <dt>Score / trigger</dt><dd>{number(data.latest?.score)} / {number(model?.cutoff)}</dd>
            <dt>Model alarm</dt><dd>{data.latest ? data.latest.anomaly ? "Anomaly" : "Normal" : "Unavailable"}</dd>
            <dt>Training samples</dt><dd>{model?.samples ?? "—"}</dd>
            <dt>Model version</dt><dd>{model?.model_id ?? "—"}{model && ` · ${model.stage} · ${model.provenance}`}</dd>
            <dt>Trained</dt><dd>{date(model?.trained_at)}</dd>
          </dl>
          <ScoreChart {...data} />
          {model?.evaluation && <details>
            <summary>Holdout evaluation ({model.provenance})</summary>
            {Object.entries(model.evaluation).filter(([mode]) => mode === "pointwise" || mode === "hysteresis")
              .map(([mode, metrics]) => <p key={mode}>
                {mode}: accuracy {number(metrics.accuracy, 3)}, precision {number(metrics.precision, 3)},
                recall {number(metrics.recall, 3)}, F1 {number(metrics.f1, 3)}
              </p>)}
          </details>}
        </article>;
      })}
    </div>
    <h3>Recent model alarms</h3>
    {status.events.length ? <ul className="events-list">{status.events.map(event => <li key={event.id}>
      {date(event.timestamp)} · {event.room.replaceAll("_", " ")} · {event.data.active ? "Raised" : "Cleared"}
      {typeof event.data.value === "number" && ` · score ${number(event.data.value)}`}
    </li>)}</ul> : <p>No model alarm transitions recorded.</p>}
  </section>;
}

export function OtaPanel({ status }: { status: OtaStatus }) {
  const data = status.coordinator;
  return <section className="feed-card" aria-label="Coordinator firmware maintenance">
    <h2>Coordinator firmware maintenance</h2>
    <dl className="maintenance-values">
      <dt>Installed / assigned</dt><dd>{data.firmware ?? "Unavailable"} / {data.ota_target ?? "Unknown"}</dd>
      <dt>State</dt><dd>{data.ota_state ?? "Unavailable"}{data.ota_progress != null && ` · ${data.ota_progress}%`}</dd>
      <dt>Configuration</dt><dd>{data.ota_configured == null ? "Unknown" : data.ota_configured ? "Configured" : "Disabled"}</dd>
      <dt>Boot ID</dt><dd>{data.boot ?? "—"}</dd>
      <dt>Started / finished (boot uptime)</dt>
      <dd>{data.ota_started_uptime_ms ?? "—"} / {data.ota_finished_uptime_ms ?? "—"} ms</dd>
      <dt>Last error</dt><dd>{data.ota_error ?? "—"}</dd>
      <dt>Living room / bedroom radio</dt><dd>{["living_room", "bedroom"].map(room =>
        data.ota_rooms?.[room] == null ? "Unknown" : data.ota_rooms[room] ? "Online" : "Offline").join(" / ")}</dd>
    </dl>
    <p>To start a supervised update, join the coordinator’s private SmartHome-Coordinator Wi-Fi and open{" "}
      <a href="http://192.168.4.1" target="_blank" rel="noreferrer">the authenticated maintenance page</a>.</p>
    {status.history.length ? <details>
      <summary>Recorded OTA events</summary>
      <ul className="events-list">{status.history.map(event => <li key={event.id}>
        {date(event.timestamp)} · {String(event.data.ota_state)} · boot {String(event.data.boot ?? "—")}
        {event.data.ota_error ? ` · ${String(event.data.ota_error)}` : ""}
      </li>)}</ul>
    </details> : <p>No OTA transitions recorded by this gateway.</p>}
  </section>;
}
