# Final project acceptance evidence

## Physical deployment

The current Windows lab run matched the USB identities of three Yolo UNO ESP32-S3 boards to their saved deployment roles. COM9 carried live coordinator USB CDC traffic, COM10 reported the living-room role, and COM11 reported the bedroom role. Both rooms reported encrypted peer configuration. The coordinator reported firmware 3.0.0, channel 11, and both rooms online. The CoreIOT gateway reported two online child devices.

The passive capture covered 219 physical sensor packets over 327 seconds. All 109 living-room records contained temperature, humidity, PIR and ADC values. All 110 bedroom records contained temperature, humidity and PIR values. The test measured sensor availability. Physical PIR transitions and calibrated light stimuli require supervised observation.

| Room | Packets | Mean gap (s) | Median (s) | P95 (s) | Min–max (s) | Freshness spot check (s) |
|---|---:|---:|---:|---:|---:|---:|
| Living room | 109 | 3.000 | 2.999 | 3.022 | 2.961–3.040 | 1.859 |
| Bedroom | 110 | 3.000 | 3.000 | 3.027 | 2.952–3.053 | 1.058 |

Room sequences include heartbeat, telemetry and ACK frames. The 162 and 163 sequence positions between the persisted telemetry frames include intervening traffic. The coordinator’s peer-level missed-frame counter remained zero in the sampled window for both rooms. See [measurement summary](FINAL_SENSOR_WINDOW.json). Command ACK rate, physical output success and reconnect timing require their own recorded trials.

The operator confirmed stable ordinary room air before the independent 15-minute training capture. Each room contributed 300 valid DHT20 pairs. The trainer fitted two physical-data models at standardized-distance threshold 3.0. These models have stage `TRAINED`. Holdout evaluation and deployment are pending. See [training window and sample statistics](FINAL_NORMAL_TRAINING.json).

## Acceptance matrix

| Criterion | Observed during this pass | Acceptance evidence outstanding |
|---|---|---|
| T04 · Embedded TinyML | Software packet-to-gateway-to-SQLite and MQTT test passed. The dashboard can show class and inference time. | Independently trained model, room-node deployment, ESP32-S3 inference timing and flash/RAM measurement. |
| T05 · Training and export | Trainer rejects invalid sensor samples and cross-split overlaps. Regression uses controlled fixtures. | Operator-labeled sessions, validation/test results, comparison with majority baseline and exported header. |
| T06 · ESP-NOW | Two real rooms streamed on channel 11, with encrypted peers reported and zero coordinator-reported misses in the passive sample. | Correlated supervised output ACK and node reconnect trials. |
| T07 · Embedded Web | Coordinator firmware builds with authenticated AP controls. | Control and physical observation from the AP with the PC gateway stopped. |
| T08 · Gateway | COM9 USB CDC, both rooms and 219 persisted physical samples observed. | Supervised control trials and ACK timing. |
| T09 · Environmental AI | Two preliminary models fitted to 300 operator-labeled physical samples per room. Artifact and end-to-end software tests passed. | Labeled holdouts, deployed model, real anomaly/recovery, SQLite transitions and tenant publication. |
| T10 · Dashboard | Production build and authenticated API checks passed. | Browser captures with observed loads, including four-pixel RGB color and brightness. |
| T11 · CoreIOT Dashboard | Gateway reported connected with two online children. | Tenant charts and fresh RPC trials with command ID, firmware ACK and physical result. |
| T12 · RuleChain | Predicate regression passed. | Tenant configuration export, alarm creation, deduplication, hysteresis and clearing. |
| T13 · Notification | Owner reports existing functionality. | Matching alarm and actual receipt by the authorized recipient. |
| T14 · OTA | The previously assigned 3.0.1 matched its original manifest over verified TLS. The pre-password rebuild had the same title/version and a different SHA-256. Live coordinator 3.0.0 reported `IDLE`. | Final rebuilt candidate assignment, device readiness, approved recorded installation, recovery and rechecks. |
| T15 · Synchronization | MQTT connected and both children online. Broker-double tests passed. | Actual bidirectional correlation, node outage, offline refusal, WAN recovery and buffered samples. |
| N01 · Assistant | All five frozen offline corpora passed the scored plan metric. The live bedroom temperature query succeeded. The live comparative wording initially failed, then passed a regression test covering two fresh rooms and a missing room. | Recheck the comparative query on the restarted hardware gateway. Record observed hardware-backed commands and separately measure a live LLM path if enabled. |
| N02 · XiaoZhi | The pinned desktop loader registered all seven tools. Four direct calls through the installed adapter succeeded against the live gateway (status, sensor, history and assistant query). | Manual Mic, speech and response audio, three actuation tools under observation, and voice trial timing. |
| N06 · Event History | Actual SQLite telemetry and software persistence checks available. | Visible, durable anomaly, command, room reconnect and alarm events correlated with the current run. |

Portfolio scope is 12 raw technology points or 14 if T04/T05 are accepted. The rubric caps these at 8 points. The matrix records evidence available for lecturer assessment.
