# Evidence index

The [final project acceptance matrix](FINAL_PROJECT_ACCEPTANCE.md) records the current three-board channel-11 run and links the physical sensor window. Earlier runs below retain their original status and dates.

## V3.1.0 release candidate

The saved supervised load runs ending in `e15536a8` and `f01974b9` each record four observed outputs. A later run ending in `f631a77b` records a failed first trial. Keep all three records and repeat the supervised four-output check for the final demo. Current owner reports describe the deployment after GPIO correction. The release did not reflash any board.

The latest release preflight could not open the requested coordinator serial port. Preserve that blocked result separately from older physical runs and owner observations. The pinned desktop loader registered seven tools in the installed checkout. This validates plugin registration. Actual paired audio and tenant setup are owner-reported until corresponding sanitized recordings and exports are included.

Capture each live trial with a build commit, room/node IDs, date, observed values and sanitized logs. Attach a timestamp from the final recording. The course score requires evidence of the feature in the report and demo.

| Trial | Feature and rubric | Source | Report section | Available evidence | Capture in the demo |
|---|---|---|---|---|---|
| E01 | F01, T06 hardware ESP-NOW | firmware/common | 3.1–3.3 | PlatformIO builds | Both nodes, serial sequences, radio loss and telemetry |
| E02 | F02, T08 and T15 confirmed cloud control | gateway/app/iot | 3.4 and 3.6.1 | Fake serial/MQTT test results | Matching CoreIOT RPC ID, serial ACK, physical output and reconnect |
| E03 | F03, T07 device web | firmware/coordinator/main.cpp | 3.2.2 | Coordinator build | Private AP, live sensor values and observed actuator |
| E04 | F04, T10/N06 local events | web-dashboard/src, gateway/app/storage/events.py | 3.4 and 3.7 | Build and SQLite tests | Local control, saved alert, refresh showing persisted event |
| E05 | F05, T11 CoreIOT dashboard | coreiot/dashboards | 3.6.1 | Tenant setup specification | Dashboard, two room charts, outputs, child connect, tenant export |
| E06 | F06, T12/T13 rule alarms and delivery | coreiot/rulechains, coreiot/notifications | 3.6.2 | Predicate checks | Tenant rule execution, alarm hysteresis and received notification |
| E07 | F07, N01 model | gateway/app/ai | 3.5 and 3.7 | OpenAI-compatible mock, language benchmarks | Live provider, conditional compound plan, validated matching output |
| E08 | F08, N02 voice | gateway/app/mcp_server.py | 3.7 | MCP/API integration | Microphone, Vietnamese and English commands, speaker and actuators |
| E09 | F09, T09 local AI | ai/training, gateway/app/ai/environment.py | 3.5 | Fitting and model-event tests | Real normal/abnormal captures, fit summary, dashboard and cloud score |
| E10 | F10, T14 OTA | firmware/coordinator/ota.h | 3.6.3 | Coordinator build | Assigned package, verifiable checksum, actual version change and interrupted update |
| E11 | F11, T04/T05 TinyML | ai/training/tinyml.py, firmware/common/room_node.h | 3.5 | Collection/training/export source and room builds | Actual labels, split, confusion matrix, header, board inference timestamps and memory data |
| E12 | F02/F03/F04 offline | firmware, gateway, dashboard | 4.1–4.2 | Software simulation and test doubles | Disconnect WAN, capture local command ACK and hardware, restore cloud |
| E13 | All measured paths | benchmarks and event history | 4.2 | CSV and summary JSON | Physical latencies, packet loss, voice timings and OTA duration |

Current physical and live CoreIOT evidence is summarized in the V3.1.1 reconciliation below. T01/T02/T03 and N03/N04/N05/N07 have no submission claims.

## V3.1.1 evidence reconciliation

| Status | Evidence |
|---|---|
| `IMPLEMENTED` | T09 model lifecycle, figures and CoreIOT keys. T14 metadata, recovery logic and authenticated AP action. |
| `AUTOMATED_VERIFIED` | Serial ingestion to SQLite model transitions to broker-double publication, hysteresis, model validation, OTA gates, version/chip checks and manifests. |
| `SIMULATOR_VERIFIED` | Five language corpus reruns and held-out synthetic climate fixture. See [benchmark instructions](../../benchmarks/README.md) and the [AI workflow](../setup/LOCAL_ENVIRONMENT_AI_VI.md). |
| `OWNER_CONFIRMED` | Sensors and physical loads in both rooms, CoreIOT dashboard and RuleChain alarm, and XiaoZhi with manual mic. |
| `LIVE_EVIDENCE_VERIFIED` | Historical records `20261215T104020125376Z-e15536a8` and `20261215T105959372205Z-f01974b9` each logged four observed loads with ACKs. A later record `20261215T110026142367Z-f631a77b` retained the living-room fan ACK without observed rotation. These observations refer to their recorded runs. |
| `BLOCKED_HARDWARE_DISCONNECTED` | V3.1.1 serial, fresh load trials, physical acquisition for T09 and the OTA run for T14. Windows enumerated no serial ports during this pass. |
| `PENDING_OPERATOR_EVIDENCE` | T09 physical holdouts and tenant publication, T13 receipt, T14 physical reboot and recovery, sanitized tenant exports, synchronized voice and command video. |
| `NOT_IMPLEMENTED` | T01–T03, N03–N05 and N07. |

### Historical SQLite inventory

Read-only scan of hardware rows in the local bounded event log on 2026-12-15. No labeled sessions were found under the experiment manifest workflow. The UTC window describes retained samples, including downtime between readings.

| Room | UTC range | Rows | Complete T/RH pairs | Missing temperature / humidity / PIR / light | Interval min / median / max |
|---|---|---:|---:|---|---|
| Living room | 2026-12-15 10:12:42.511 to 12:40:46.094 | 2,782 | 2,780 | 2 / 2 / 40 / 0 | 2.811 / 3.000 / 159.002 s |
| Bedroom | 2026-12-15 10:12:42.683 to 12:40:51.395 | 2,793 | 2,647 | 146 / 146 / 40 / 2,793 (no bedroom light sensor) | 2.897 / 3.000 / 156.015 s |

Use [CoreIOT evidence capture](COREIOT_V311_VI.md) for live cloud and T13. Retain the raw SQLite file locally.

## V2.1 evidence collection

Run the [lab workflow](../LAB_VERIFICATION_GUIDE_VI.md) to generate local JSON. Capture real hardware handshake, capabilities and heartbeat before filming. The Windows discovery run found Bluetooth serial interfaces and required a verified coordinator port for hardware mode. The simulator preflight completed.

Firmware release manifests record the SHA-256 checksums of the compiled Yolo UNO coordinator 3.0.0 and 3.0.1 binaries. A tenant package, rejection case and observed version after reboot are still needed for E10. See the [OTA runbook](../../coreiot/ota/README.md).

The [benchmark results](../../benchmarks/results) include expected and predicted action slots, attempted dispatches and phase timings for E07/E13. The fixed final corpus is separate from the diagnostic data. For actual provider, hardware and voice measurements, use the trials below and record failures as well as successful samples.

## Measurement protocol

- Use the gateway event duration (monotonic clock) and record request start and confirmed endpoint externally when measuring full local or remote round trips. Export 30 cold and at least 100 warm observations where practical. Report n, min, max, mean, P50, P95 and P99.
- Use serial RX sequence gaps per boot, documented distance/channel and run time for loss. Differentiate radio sequence gaps and coordinator queue drops. Use an identifiable on/off pattern with physical observation to confirm actuators.
- For sensor-to-dashboard delay, record the time of a labeled physical stimulus and visible dashboard refresh in synchronized video or through a calibrated time source. For voice, record speech start, result and audible response with the same recording clock.
- For OTA, record assignment and reboot separately and verify the booted version. For provider latency or usage, record model ID, region, token totals and request counts without retaining private conversations.
## V2.2 acceptance runs

`scripts/verify_lab.py` writes a unique `lab-evidence/<run-id>/` directory with an isolated GET-only preflight, Git revision, firmware version when available and stage records. Run the [ten-stage lab procedure](../LAB_VERIFICATION_GUIDE_VI.md). Record functional checks after supervising the actual trial with `scripts/lab_records.py record`. Use `summarize` to read the latest status across runs. Simulator results cannot satisfy deployment acceptance.

| Evidence | Test IDs | Current standing |
|---|---|---|
| USB and room data | USB01, NODE01 | Simulator fresh sensor reads verified; USB and both physical peers pending |
| Observed loads, local UI, embedded web | LOAD01/02, WEB01/02 | Application protocol and web build covered; ACKs correlated to real output pending |
| CoreIOT chart, RPC, reconnect | CLOUD01–04 | Transport tested with doubles; sanitized tenant charts and exports pending |
| Alarm, automation, delivery | RULE01–05 | Configuration recipes prepared; tenant events and notification delivery pending |
| Model compatibility and latency | LLM01/02 | JSON/tool mock tests and fixed-state benchmark ready; live measurements pending |
| Paired Vietnamese audio | VOICE01/02 | All seven tools loaded in the pinned upstream loader; simulator integration passed; paired microphone-to-speaker capture pending |
| OTA | OTA01/02 | Builds and manifests verified; two-version physical update and faults pending |
| Local AI and phase measurements | AI01/02, PERF01 | Synthetic regression coverage; measured training, held-out real data and device timings pending |
## V3.0 hardware proof

Start with [the fixed three-board map](../hardware/FINAL_PIN_MAP.md). Save redacted ROM/CDC role results, measured flash sizes, peer registrations, PIR warmup and bright/dark raw ADC readings in USB01/NODE01. For LOAD01 keep firmware ACKs, operator observations and video showing all four bedroom pixels. Record the separate Yolo UNO OTA manifests and device update timeline for OTA01/OTA02. Store independent training/test intervals, validity flags and actual anomaly events for AI01/AI02. Simulated benchmark history stays in its original result files.
