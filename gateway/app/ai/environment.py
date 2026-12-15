"""Per-room Gaussian anomaly model and independent threshold alerts."""

from collections import defaultdict, deque
from datetime import datetime, timezone
import hashlib
import json
from math import hypot, isfinite
from statistics import fmean, pstdev


FIELDS = ("temperature", "humidity")
UNITS = ("°C", "%RH")
ALGORITHM = "standardized_distance"
SCHEMA_VERSION = 1


def finite(value):
    return type(value) in (int, float) and abs(value) <= 1e100 and isfinite(value)


def sample_valid(values):
    return (len(values) == 2 and all(map(finite, values)) and
            -40 <= values[0] <= 85 and 0 <= values[1] <= 100)


def validate_model(room, model):
    if not isinstance(model, dict):
        raise ValueError("Invalid model record")
    center, scale, cutoff = (model.get(key) for key in ("center", "scale", "cutoff"))
    if (not isinstance(center, list) or not isinstance(scale, list) or
            not sample_valid(center) or len(scale) != 2 or
            not all(finite(x) and x > 0 for x in [*scale, cutoff]) or
            type(model.get("samples")) is not int or model["samples"] < 30):
        raise ValueError("Invalid anomaly parameters")
    if "schema_version" not in model:
        if set(model) != {"center", "scale", "cutoff", "samples"}:
            raise ValueError("Incomplete model schema")
        digest = hashlib.sha256(json.dumps(model, sort_keys=True).encode()).hexdigest()[:12]
        return {**model, "model_id": f"legacy-{digest}", "stage": "TRAINED", "provenance": "legacy"}
    if (type(model["schema_version"]) is not int or model["schema_version"] != SCHEMA_VERSION or
            model.get("room") != room or model.get("algorithm") != ALGORITHM or
            model.get("features") != list(FIELDS) or model.get("units") != list(UNITS) or
            model.get("stage") not in ("TRAINED", "VALIDATED") or
            not isinstance(model.get("model_id"), str) or not 1 <= len(model["model_id"]) <= 80 or
            model.get("provenance") not in ("hardware", "synthetic")):
        raise ValueError("Incompatible model metadata")
    window = model.get("training_window_utc")
    if not isinstance(window, list) or len(window) != 2:
        raise ValueError("Invalid model training window")
    dates = [datetime.fromisoformat(value) for value in [*window, model.get("trained_at")]
             if isinstance(value, str)]
    if len(dates) != 3 or any(date.utcoffset() is None for date in dates) or not dates[0] < dates[1] <= dates[2]:
        raise ValueError("Invalid model dates")
    evaluation = model.get("evaluation")
    if model["stage"] == "VALIDATED":
        if not isinstance(evaluation, dict):
            raise ValueError("Missing model evaluation")
        for key in ("pointwise", "hysteresis"):
            stats = evaluation.get(key)
            if not isinstance(stats, dict) or any(type(stats.get(k)) is not int or stats[k] < 0
                                                    for k in ("tp", "tn", "fp", "fn")):
                raise ValueError("Invalid evaluation counts")
            if any(stats.get(k) is not None and (not finite(stats[k]) or not 0 <= stats[k] <= 1)
                   for k in ("accuracy", "precision", "recall", "f1", "false_positive_rate")):
                raise ValueError("Invalid evaluation metric")
    return model


def load_monitor(path, rooms, emit, publish, mock, fresh_seconds=12):
    monitor = EnvironmentMonitor(emit, publish=publish, fresh_seconds=fresh_seconds)
    try:
        if path.stat().st_size > 1024 * 1024:
            raise ValueError("Oversized model file")
        def reject_constant(_value):
            raise ValueError("Nonfinite JSON constant")
        data = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)
        if not isinstance(data, dict) or not data or set(data) - set(rooms):
            raise ValueError("Unknown room or invalid model file")
    except FileNotFoundError:
        return monitor
    except (OSError, ValueError, RecursionError):
        monitor.invalid.update(rooms)
        return monitor
    for room, model in data.items():
        try:
            model = validate_model(room, model)
            if model["provenance"] == "synthetic" and not mock:
                raise ValueError("Synthetic model requires simulator")
            monitor.models[room] = model
        except (ValueError, TypeError, OverflowError):
            monitor.invalid.add(room)
    return monitor


def fit(samples):
    if len(samples) < 30:
        raise ValueError("Collect at least 30 representative normal readings per room")
    if not all(map(sample_valid, samples)):
        raise ValueError("Invalid temperature or humidity sample")
    center = [fmean(col) for col in zip(*samples)]
    scale = [max(0.2, pstdev(col)) for col in zip(*samples)]
    scores = sorted(distance(sample, center, scale) for sample in samples)
    cutoff = max(3.0, scores[int(0.98 * (len(scores) - 1))])
    return {"center": center, "scale": scale, "cutoff": cutoff, "samples": len(samples)}


def distance(values, center, scale):
    return hypot(*((value - mean) / spread for value, mean, spread in zip(values, center, scale)))


def alarm_active(value, high, active):
    return value > high * 0.8 if active else value >= high


class EnvironmentMonitor:
    def __init__(self, emit, models=None, publish=None, fresh_seconds=12):
        self.emit = emit
        self.models = {room: validate_model(room, model) for room, model in (models or {}).items()}
        self.publish = publish
        self.active = defaultdict(dict)
        self.invalid = set()
        self.history = defaultdict(lambda: deque(maxlen=120))
        self.latest = {}
        self.fresh_seconds = fresh_seconds

    def __call__(self, packet):
        values = {}
        temperature, humidity = packet.temperature, packet.humidity
        fresh = 0 <= (datetime.now(timezone.utc) - packet.timestamp).total_seconds() <= self.fresh_seconds
        for key, value, high, low in (
            ("high_temperature", temperature, 35.0, 33.0),
            ("high_humidity", humidity, 80.0, 75.0),
        ):
            if fresh and finite(value):
                values[key] = self.transition(packet.room, key, value, high, low, "threshold")
        model = self.models.get(packet.room)
        values["model_available"] = bool(model)
        timestamp = packet.timestamp.isoformat()
        self.latest[packet.room] = {"timestamp": timestamp, "score": None, "anomaly": None}
        if model:
            values.update(model_version=model["model_id"], anomaly_threshold=model["cutoff"])
        score = None
        if model and fresh and sample_valid([temperature, humidity]):
            score = distance([temperature, humidity], model["center"], model["scale"])
        if finite(score):
            values["anomaly_score"] = round(score, 4)
            values["environment_anomaly"] = self.transition(
                packet.room, "environment_anomaly", score, model["cutoff"], model["cutoff"] * 0.8, "model",
                model_version=model["model_id"], sampled_at=timestamp,
            )
            point = {"timestamp": timestamp, "score": values["anomaly_score"],
                     "anomaly": values["environment_anomaly"]}
            self.latest[packet.room] = point
            self.history[packet.room].append(point)
        if self.publish:
            self.publish(packet.node_id, values, int(packet.timestamp.timestamp() * 1000))

    def transition(self, room, name, value, high, low, source, **metadata):
        active = self.active[room].get(name, False)
        changed = value > low if active else value >= high
        if changed != active:
            self.active[room][name] = changed
            self.emit("alert" if source == "threshold" else "anomaly", room, {
                "name": name, "active": changed, "value": round(value, 4), "trigger": high, "clear": low, **metadata,
            })
        return changed
