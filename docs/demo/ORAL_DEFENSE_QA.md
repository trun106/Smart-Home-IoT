# Oral defense

**How do you know a command completed?** The room firmware receives the ID, validates the output capability, applies the GPIO or NeoPixel state and sends an application ACK carrying the same ID. The coordinator and gateway correlate it. The observed fan or LED verifies physical behavior independently.

**Why use a PC gateway?** It connects the constrained ESP-NOW nodes to a durable event log, local web UI and a single CoreIOT MQTT Gateway session. The coordinator can still serve its maintenance UI when the PC or Internet is unavailable.

**What does T15 add to telemetry publication?** The gateway announces named children and their profile, publishes each child's telemetry and attributes, receives child RPCs and handles disconnect/reconnect. A complete trial needs live tenant evidence.

**How does a lost reply behave?** Retries use the same ID. The room caches recent outcomes. A missing ACK leaves a timed-out result. A command using a new ID requires checking fresh observed state if the previous status was uncertain.

**How do you prevent invalid language actions?** A closed vocabulary handles ordinary commands. The optional model emits typed plans from an allowed device context. The gateway validates exact capabilities, parameters and fresh conditional readings before calling the shared execution service.

**How is anomaly detection different from a thermal alarm?** The anomaly score uses a fitted mean and variance per measured feature. The thermal alarm uses configured absolute thresholds and hysteresis. Both are visible as distinct event types.

**What is measured today?** The repo contains builds, tests and simulator language measurements. Physical telemetry latency, radio loss, cloud RPC, voice, OTA and true model accuracy need the separate trials in the evidence index.
