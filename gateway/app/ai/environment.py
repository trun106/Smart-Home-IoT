"""Per-room Gaussian anomaly model and independent threshold alerts."""

from collections import defaultdict
from math import isfinite
from statistics import fmean, pstdev


FIELDS = ("temperature", "humidity")


def fit(samples):
    if len(samples) < 30:
        raise ValueError("Collect at least 30 representative normal readings per room")
    center = [fmean(col) for col in zip(*samples)]
    scale = [max(0.2, pstdev(col)) for col in zip(*samples)]
    scores = sorted(distance(sample, center, scale) for sample in samples)
    cutoff = max(3.0, scores[int(0.98 * (len(scores) - 1))])
    return {"center": center, "scale": scale, "cutoff": cutoff, "samples": len(samples)}


def distance(values, center, scale):
    return sum(((value - mean) / spread) ** 2 for value, mean, spread in zip(values, center, scale)) ** 0.5


class EnvironmentMonitor:
    def __init__(self, emit, models=None, publish=None):
        self.emit = emit
        self.models = models or {}
        for model in self.models.values():
            center, scale, cutoff = model["center"], model["scale"], model["cutoff"]
            if (len(center) != 2 or len(scale) != 2 or
                    not all(isfinite(value) for value in [*center, *scale, cutoff]) or
                    min(*scale, cutoff) <= 0):
                raise ValueError("Invalid anomaly model")
        self.publish = publish
        self.active = defaultdict(dict)

    def __call__(self, packet):
        values = {}
        temperature, humidity = packet.temperature, packet.humidity
        for key, value, high, low in (
            ("high_temperature", temperature, 35.0, 33.0),
            ("high_humidity", humidity, 80.0, 75.0),
        ):
            if value is not None:
                values[key] = self.transition(packet.room, key, value, high, low, "threshold")
        model = self.models.get(packet.room)
        if model and temperature is not None and humidity is not None:
            score = distance([temperature, humidity], model["center"], model["scale"])
            values["anomaly_score"] = round(score, 4)
            values["environment_anomaly"] = self.transition(
                packet.room, "environment_anomaly", score, model["cutoff"], model["cutoff"] * 0.8, "model",
            )
        if values and self.publish:
            self.publish(packet.node_id, values, int(packet.timestamp.timestamp() * 1000))

    def transition(self, room, name, value, high, low, source):
        active = self.active[room].get(name, False)
        changed = value > low if active else value >= high
        if changed != active:
            self.active[room][name] = changed
            self.emit("alert" if source == "threshold" else "anomaly", room, {
                "name": name, "active": changed, "value": round(value, 4), "trigger": high, "clear": low,
            })
        return changed
