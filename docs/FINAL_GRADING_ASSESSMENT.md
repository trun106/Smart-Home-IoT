# V3.1.1 grading assessment

Use the [final project acceptance matrix](evidence/FINAL_PROJECT_ACCEPTANCE.md) for the latest lab evidence and outstanding items. The release-candidate assessment below describes an earlier lab pass.

The table below grades scope and repeatable release evidence. Historical supervised LOAD01 success and a later failed observation are retained. The owner reports that both rooms and the CoreIOT deployment work. V3.1.1 hardware capture is `BLOCKED_HARDWARE_DISCONNECTED`. See [evidence categories and recorded runs](evidence/EVIDENCE_INDEX.md#v311-evidence-reconciliation).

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
| T06 | ESP-NOW wireless | 1.5 | OWNER_CONFIRMED | Two room builds and historical supervised loads. New serial packet and loss capture blocked while boards are disconnected. |
| T07 | Self-implemented on-device web server | 1.0 | AUTOMATED_VERIFIED | Yolo UNO USB and private maintenance AP build. E03 on-device capture pending. |
| T08 | PC/Raspberry Pi IoT Gateway | 1.0 | SIMULATOR_VERIFIED | FakeSerial and broker double plus simulator preflight. Current live run blocked while boards are disconnected. |
| T09 | Local gateway AI detection and publication | 1.0 | SIMULATOR_VERIFIED | Model lifecycle, authenticated status, held-out synthetic evaluation and serial-to-broker-double test. AI01/AI02 on physical labeled data and tenant publication pending. |
| T10 | Local gateway dashboard | 1.0 | SIMULATOR_VERIFIED | Gateway API tests and dashboard build. E04 live capture pending. |
| T11 | CoreIOT dashboard/template and remote control | 1.0 | OWNER_CONFIRMED | Owner confirms dashboard operation. CLOUD02–CLOUD03 tenant exports and correlated live RPC capture pending. |
| T12 | CoreIOT RuleChain smart features | 1.0 | OWNER_CONFIRMED | Owner confirms alarms. RULE01/RULE02/RULE04/RULE05 tenant evidence pending. |
| T13 | Threshold notification | 0.5 | PENDING_OPERATOR_EVIDENCE | F06 creation-only notification rule, hysteresis and receipt capture guide. RULE03 actual delivery pending. |
| T14 | OTA firmware update | 2.0 | AUTOMATED_VERIFIED | S3 3.0.0/3.0.1 builds, manifests, maintenance gates, checked transfer and post-boot recovery checks. OTA01/OTA02 physical trial pending. |
| T15 | CoreIOT Gateway synchronization | 2.0 | SIMULATOR_VERIFIED | Child registry and test-double RPC. Owner confirms live telemetry. Reconnect capture pending. |
| N01 | LLM virtual assistant | 1.0 | SIMULATOR_VERIFIED | Model call and schema test doubles. E07 live provider pending. |
| N02 | Voice and audio | 1.0 | OWNER_CONFIRMED | Owner confirms paired Manual Mic. Seven MCP tools verified in loader. VOICE01/VOICE02 capture pending. |
| N03 | LVGL | 1.0 | NOT_IMPLEMENTED | No LVGL hardware/UI |
| N04 | AI on device GPU | 1.0 | NOT_IMPLEMENTED | No GPU target |
| N05 | Custom mobile app | 1.0 | NOT_IMPLEMENTED | Responsive web UI |
| N06 | Custom dashboard detecting and logging events | 1.0 | SIMULATOR_VERIFIED | Event persistence and dashboard build. E04/E09 live demonstration pending. |
| N07 | Self-hosted ThingsBoard | 1.0 | NOT_IMPLEMENTED | No local ThingsBoard deployment |

| Evidence tier | Technology raw / capped | Advanced raw / capped |
|---|---:|---:|
| Priority portfolio including partial tenant work | 12 / 8 | 3 / 1 |
| Implemented candidates | 9.5 / 8 | 3 / 1 |
| Simulation-verified subset of implemented candidates | 5 / 5 | 3 / 1 |
| Fully evidenced against this release's lab checklist | Pending | Pending |

The 9.5 implemented technology candidates are T06, T07, T08, T09, T10, T14 and T15. T11–T13 account for the remaining 2.5 portfolio points and need a real tenant, exported configuration and received notification. The simulation subset counts T08, T09, T10 and T15. N01, N02 and N06 passed applicable local tests. Live model, audio and dashboard evidence remain pending.

The rubric caps technology at 8, advanced techniques at 1 and the report at 2, with an overall cap of 10. The priority portfolio is 12 raw technology points and 3 raw advanced points. Awarded points depend on the lecturer's assessment of the recorded evidence and report.

See the [evidence index](evidence/EVIDENCE_INDEX.md) for test cases, sources, screenshots and report locations.
