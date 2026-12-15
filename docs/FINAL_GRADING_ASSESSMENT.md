# V3.1.0 grading assessment

Use this table with [report chapters and figure captions](report/REPORT_DRAFT.md) and the [recording sequence](FINAL_RELEASE_NOTES.md). Software tests and saved physical observations have different scope.

| Criterion | Release evidence and final capture |
|---|---|
| T06, T08, T10 | Protocol, gateway and UI software checks. Saved supervised load results are mixed. Capture fresh telemetry in both rooms, USB role, and four observed outputs with firmware ACKs. |
| T07 | Embedded maintenance server builds. Capture the coordinator's private web UI on the real board and demonstrate a confirmed control. |
| T09 | Local threshold events and fitted-model integration are present. Collect independent labeled sessions, fit on physical data, and capture a model event reaching CoreIOT. |
| T11, T12, T15 | The owner reports a working dashboard, visible RuleChain alarms and actual telemetry. Export a sanitized reusable dashboard template and capture separate sensor keys, child RPC, alarm creation and clearing, and reconnect synchronization. |
| T13 | Record an actual notification reaching the authorized recipient with the relevant alarm timestamp. |
| T14 | S3 builds and image manifests are software checks. Capture a safe update and recovery on a spare board before claiming OTA acceptance. |
| N01, N02, N06 | Offline assistant case results, pinned desktop tool registrations and local event tests are available. Record paired manual-mic interaction and persisted command or alarm history. Live FastAPI model-provider timing requires a separate trial. |

Progress is based on software and build verification. Official grading needs report/demo evidence of implemented elements. Hardware and cloud execution remain pending.

| ID | Official element | Pts | Status | Feature / evidence |
|---|---|---:|---|---|
| T01 | I2C sensor on Tasmota | 0.5 | NOT_IMPLEMENTED | Tasmota sensor device unavailable |
| T02 | Modbus RS485 sensor | 1.0 | NOT_IMPLEMENTED | RS485 sensor and transceiver unavailable |
| T03 | Sensor connected over BLE | 1.5 | NOT_IMPLEMENTED | BLE sensor/peer unavailable |
| T04 | Device TinyML inference | 1.0 | PARTIAL | F11, optional build path; trained real model and device trial pending |
| T05 | Data collection, training and TinyML export | 1.0 | PARTIAL | F11, collection and export code; independent real sessions pending |
| T06 | ESP-NOW wireless | 1.5 | IMPLEMENTED_UNVERIFIED | F01, two room builds and Yolo UNO coordinator; E01 hardware packets/loss pending |
| T07 | Self-implemented on-device web server | 1.0 | IMPLEMENTED_UNVERIFIED | F03, Yolo UNO native USB and private maintenance AP build; E03 hardware UI pending |
| T08 | PC/Raspberry Pi IoT Gateway | 1.0 | SIMULATION_VERIFIED | F02/F05, FakeSerial and fake MQTT; E02 pending |
| T09 | Local gateway AI detection and publication | 1.0 | SIMULATION_VERIFIED | F09, synthetic model tests; AI01/AI02 real-data training, held-out validation and publication pending |
| T10 | Local gateway dashboard | 1.0 | SIMULATION_VERIFIED | F04, gateway API tests and dashboard build; E04 live trial pending |
| T11 | CoreIOT dashboard/template and remote control | 1.0 | PARTIAL | F05, tenant profile and dashboard/RPC recipe; CLOUD02–CLOUD03 tenant evidence pending |
| T12 | CoreIOT RuleChain smart features | 1.0 | PARTIAL | F06, polling and offline alarm, RuleChain and opt-in automation recipes; RULE01/RULE02/RULE04/RULE05 pending |
| T13 | Threshold notification | 0.5 | PARTIAL | F06, creation-only notification rule and hysteresis; RULE03 actual delivery pending |
| T14 | OTA firmware update | 2.0 | IMPLEMENTED_UNVERIFIED | F10, ESP32-S3 3.0.0/3.0.1 builds, target-specific manifests and post-boot checks; OTA01/OTA02 physical trial pending |
| T15 | CoreIOT Gateway synchronization | 2.0 | SIMULATION_VERIFIED | F02/F05, child registry and RPC test doubles; E02 live tenant pending |
| N01 | LLM virtual assistant | 1.0 | SIMULATION_VERIFIED | F07, model call/schema mocked; E07 live provider pending |
| N02 | Voice and audio | 1.0 | SIMULATION_VERIFIED | F08, MCP tool/API covered; VOICE01/VOICE02 desktop audio pending |
| N03 | LVGL | 1.0 | NOT_IMPLEMENTED | No LVGL hardware/UI |
| N04 | AI on device GPU | 1.0 | NOT_IMPLEMENTED | No GPU target |
| N05 | Custom mobile app | 1.0 | NOT_IMPLEMENTED | Responsive web UI |
| N06 | Custom dashboard detecting and logging events | 1.0 | SIMULATION_VERIFIED | F04/F09, saved events and dashboard build; E04/E09 live demonstration pending |
| N07 | Self-hosted ThingsBoard | 1.0 | NOT_IMPLEMENTED | No local ThingsBoard deployment |

| Evidence tier | Technology raw / capped | Advanced raw / capped |
|---|---:|---:|
| Priority portfolio including partial tenant work | 12 / 8 | 3 / 1 |
| Implemented candidates | 9.5 / 8 | 3 / 1 |
| Simulation-verified subset of implemented candidates | 5 / 5 | 3 / 1 |
| Hardware/cloud verified | 0 / 0 | 0 / 0 |

The 9.5 implemented technology candidates are T06, T07, T08, T09, T10, T14 and T15. T11–T13 account for the remaining 2.5 portfolio points and need a real tenant, exported configuration and received notification. The simulation subset counts T08, T09, T10 and T15. N01, N02 and N06 passed applicable local tests. Live model, audio and dashboard evidence remain pending.

**Evidence-ready technology score** 0 raw / 0 capped out of 8. **Evidence-ready advanced score** 0 raw / 0 capped out of 1. The report is a draft; the lecturer assesses the report and any partial credit. The rubric caps the report at 2 and the overall project score at 10.

See the [evidence index](evidence/EVIDENCE_INDEX.md) for test cases, sources, screenshots and report locations.
