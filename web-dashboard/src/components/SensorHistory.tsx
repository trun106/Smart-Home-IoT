"use client";

import { useEffect, useRef } from "react";
import { GatewayEvent } from "@/lib/api";

export default function SensorHistory({ events, room }: { events: GatewayEvent[]; room: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const target = canvas.current;
    if (!target) return;
    const samples = events.filter(event => event.room === room).slice().reverse();
    const paint = () => {
      const width = Math.max(240, target.clientWidth);
      const height = 140;
      const ratio = window.devicePixelRatio || 1;
      target.width = width * ratio;
      target.height = height * ratio;
      const context = target.getContext("2d");
      if (!context) return;
      context.scale(ratio, ratio);
      context.clearRect(0, 0, width, height);
      context.font = "12px system-ui, sans-serif";

      const series = [
        { key: "temperature", color: "#ffb37c", label: "Temperature °C" },
        { key: "humidity", color: "#80d9ec", label: "Humidity %" },
      ];
      for (const [index, { key, color, label }] of series.entries()) {
        const values = samples.map(event => event.data[key]);
        const observed = values.filter((value): value is number => typeof value === "number");
        const y0 = index * 68;
        context.fillStyle = color;
        if (!observed.length) {
          context.fillText(label + " · Waiting for samples", 6, y0 + 14);
          continue;
        }
        const low = Math.min(...observed);
        const high = Math.max(...observed);
        const bounds = low === high ? low.toFixed(1) : low.toFixed(1) + "–" + high.toFixed(1);
        context.fillText(label + " · " + bounds, 6, y0 + 14);
        context.strokeStyle = color;
        context.lineWidth = 2;
        context.beginPath();
        let hasPrevious = false;
        for (const [i, value] of values.entries()) {
          if (typeof value !== "number") {
            hasPrevious = false;
            continue;
          }
          const x = 8 + i * (width - 16) / Math.max(1, values.length - 1);
          const y = y0 + 58 - 33 * (value - low) / Math.max(0.05, high - low);
          if (hasPrevious) context.lineTo(x, y);
          else context.moveTo(x, y);
          context.fillRect(x - 1, y - 1, 3, 3);
          hasPrevious = true;
        }
        context.stroke();
      }
    };
    const resize = new ResizeObserver(paint);
    resize.observe(target);
    paint();
    return () => resize.disconnect();
  }, [events, room]);

  return <canvas ref={canvas} style={{ width: "100%", height: 140 }}
    role="img" aria-label="Temperature and humidity readings from oldest to newest. Values appear in the event list." />;
}
