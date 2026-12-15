# Hybrid edge–cloud intelligent smart home

Vietnam National University – Ho Chi Minh City
Ho Chi Minh City University of Technology
Faculty of Computer Science and Engineering
Course Project Report · Internet of Things · Semester 261
Instructor · Dr. Nguyễn Hòa Hưng
Class code, group code, team roster and submission date · Pending

## Submission information

| Item | Information |
|---|---|
| GitHub repository | https://github.com/trun106/Smart-Home-IoT |
| Demo video | Pending lab capture and upload |
| Public CoreIOT dashboard | Pending tenant configuration and sharing approval |
| Submission date | Pending |

Insert the [task assignment table](TASK_ASSIGNMENT_TEMPLATE.md) and [technology self-assessment](SELF_ASSESSMENT.md) here. Update the Word table of contents after placing the six chapters.

## List of abbreviations

ACK — application acknowledgement
ADC — analog-to-digital converter
ESP-NOW — Espressif connectionless peer transport
LLM — large language model
MCP — Model Context Protocol
OTA — over-the-air update
PIR — passive infrared
RPC — remote procedure call
TinyML — machine learning on constrained hardware

# Chapter 1. Introduction

## 1.1 Problem statement

Smart-home control becomes ambiguous when the same device type appears in multiple spaces or a speaker refers to a previous action. Networks can also lose connectivity while a household still needs to control lights and fans. HomeBench evaluates both valid and invalid home instructions and motivates measuring unsafe or unsupported request handling alongside language accuracy [2]. This project addresses a two-room low-voltage demonstration with confirmed outputs, shared state and bilingual control.

## 1.2 Related solutions

| Work | Relevant capability | Project use |
|---|---|---|
| TinyRAG [1] | Structured plans, retrieval and device context | Preserve contextual disambiguation and central validation |
| HomeBench [2] | Evaluation on valid and invalid single- and multi-device requests | Include explicit refusal, ambiguity and compound commands in the test corpus |
| ThingsBoard [4] | Gateway-managed devices, telemetry and RPC | Integrate CoreIOT through the documented Gateway wire protocol |
| Reference archive [10] | Session-oriented agents and YAML grounding | Reuse the design idea of scoped context; keep the existing repository architecture |

## 1.3 Project objectives

Deploy three OhStem Yolo UNO ESP32-S3 boards as the USB coordinator and two room nodes, maintain local control during Internet loss and synchronize child devices and confirmed RPCs with CoreIOT. Target local command-to-hardware ACK P95 below 500 ms, offline language P95 below 100 ms, at least 95% intent accuracy, at least 93% slot F1 and full rejection on the defined safety test set. Hardware timing remains an experimental objective.

## 1.4 Proposed features

F01 senses temperature, humidity, motion and raw light. F02 correlates validated commands with outputs. F03 hosts a private web interface on the coordinator. F04 exposes a PC dashboard and event history. F05 synchronizes cloud children and RPC. F06 creates alarm and notification scenarios. F07 handles deterministic and optional LLM requests in Vietnamese and English. F08 provides voice-facing MCP tools. F09 classifies anomalous environment samples on the gateway. F10 fetches and verifies assigned coordinator firmware. F11 exports a compact optional model for YoloUNO.

## 1.5 Scope and limitations

The demonstration uses low-voltage appliances and firmware-confirmed outputs. A physical fan rotation sensor or independent electrical feedback is outside this design. The simulator and build results are present. Physical wiring, radio behavior, cloud operation, product voice latency, live OTA and model performance on real sensor data still require evidence.

## 1.6 Report structure

Chapter 2 presents the layers and grading map. Chapter 3 describes implementation. Chapter 4 gives test conditions and available measurements. Chapter 5 records limitations and follow-up trials. Chapter 6 covers installation and operation.

# Chapter 2. System analysis

## 2.1 Architecture

The local gateway model consolidates control and monitoring on a PC while room nodes remain on a fixed-channel ESP-NOW network. CoreIOT is a management and remote-control plane. A private embedded web interface remains available without the PC. See the overall architecture diagram in [System design](../architecture/SYSTEM.md).

## 2.2 Functional decomposition

Acquisition, transport, control confirmation, monitoring, alarms, assistant planning and maintenance are distinct functions. The decomposition and command sequence diagrams show their dependencies in [System design](../architecture/SYSTEM.md).

## 2.3 Feature layers

- **Sensor**. DHT20 uses the YoloUNO I2C mapping documented by OhStem [5]. PIR uses a digital input and light uses raw ADC. Optional TinyML consumes climate readings.
- **Communication**. ESP-NOW reduces infrastructure dependencies and supports encrypted unicast with configured peers [3]. USB JSON lines carry serial messages. MQTT synchronizes downstream rooms with the server [4].
- **Gateway**. FastAPI owns validation, device freshness and command lifecycle. SQLite tracks state transitions, measurements, and diagnostics.
- **AI**. A bounded deterministic router handles common requests. An optional provider proposes structured plans. Local environmental anomaly scoring is a separate sensor-based algorithm.
- **Application**. The coordinator serves an embedded browser, Next.js shows the home and events, and CoreIOT supplies remote dashboard, RuleChain and OTA workflow. The voice adapter connects XiaoZhi [7].

## 2.4 Technology mapping

Insert [the feature mapping](FEATURE_TECHNOLOGY_MAPPING.md) into the Word template and link the grading assessment.

## 2.5 Additional techniques

Command IDs, application-level retries, freshness timestamps and hysteresis improve diagnosability. The established FAISS implementation uses deterministic feature hashing. Compiled lexical matching is used for fast bilingual normalization.

See [T09/T14 architecture](T09_T14_IMPLEMENTATION.md) for editable diagrams decomposing sensor collection, gateway inference, deterministic RuleChain and optional Cloud LLM planning. The OTA figure locates both app slots and the partition that selects the boot image.

## 2.6 Hardware list

The inventory and wiring figures are in [Hardware wiring and flashing](../hardware/WIRING_AND_FLASH.md). Record actual board revisions, module part numbers and pin choices after inspection.

# Chapter 3. System implementation

## 3.1 Hardware and wiring diagrams

Follow the hardware guide and add photos with board labels, power arrangements and connector mapping. The fixed GPIO map uses 11/12 for I²C, 8 for PIR, 10/17 for fan S1/S2, 18 for the room light and 1 for the living-room ADC. The physical team records each board revision and confirms wiring before applying loads. [Final pin map](../hardware/FINAL_PIN_MAP.md)

## 3.2 Device firmware

The coordinator and both room builds share a compact versioned packet. The sensors are polled on schedules and the radio callback queues messages. The coordinator's T07 web server renders sensor and output data, receives authenticated requests on the maintenance AP and returns the same application confirmation semantics.

## 3.3 Device-to-device communication

Configured MACs and link keys protect unicast frames. The coordinator logs room online changes, sequence gaps, packet drops and firmware version. It retries under a bounded schedule. The room node uses the current boot nonce and a cache of recently processed command IDs. See the [protocol specification](../architecture/SYSTEM.md).

## 3.4 PC gateway

The YAML registry defines room identity and control capabilities. Commands use a bounded queue, normalized parameters and ACK matching. Sensor and output statuses update after validated telemetry or firmware acknowledgements. FastAPI exposes authenticated operator and viewer roles. Shared event metadata is recorded in SQLite, while assistant context is per conversation.

## 3.5 Artificial intelligence

The assistant normalizes Vietnamese, Vietnamese without accents and English, resolves device and room aliases from the registry, and uses session-scoped context for explicit follow-ups. It validates compound plans before dispatch and evaluates one-shot conditions against fresh telemetry. If configured, an OpenAI-compatible endpoint proposes one bounded plan, which is validated before control. Local inference for environmental anomaly detection fits room-specific distributions on labeled normal periods. The optional embedded classifier trains on independent labeled session windows, reports validation and test metrics, and exports three float coefficients. The data collection, fitting, evaluation and deployment procedure is in [Local sensor AI](../../ai/README.md).

The [implementation appendix](T09_T14_IMPLEMENTATION.md) gives the per-room scoring and hysteresis equations. The operator records three independent data sessions. Gateway startup validates model parameters and provenance. Fresh inference feeds the authenticated dashboard, SQLite alarm transitions and timestamped telemetry over MQTT.

## 3.6 CoreIOT

F05 connects child devices via Gateway MQTT, publishes telemetry and client attributes, and returns an RPC outcome based on the local command service. Use the [tenant setup guide](../../coreiot/README.md) to create entities, charts and control widgets. T12/T13 use the cloud RuleChain and notification profiles. The coordinator updater reads the assigned package over HTTPS, verifies SHA-256, installs to the other app partition and reports the booted version [6].

## 3.7 Advanced features

XiaoZhi can call room, action, scene and sensor tools. Explicit actions go straight to the validated gateway service. The local dashboard records events from the command lifecycle and sensor detector. Voice microphone-to-speaker measurements remain pending.

The pinned XiaoZhi plugin registers `get_status`, `control_device`, `execute_scene`, `query_events`, `query_sensor`, `ask_tinyrag` and `set_bedroom_rgb`, all with prefix `smarthome.`. The V3.1.1 coordinator dashboard shows recorded OTA states and points the operator to the authenticated AP for initiating an update. The two-slot update sequence and recovery conditions are described in [T09/T14 implementation](T09_T14_IMPLEMENTATION.md).

The original Smart-Home-IoT source contributed the simulator, YAML configuration, FastAPI entry point, Next.js dashboard, FAISS memory and voice adapter. The firmware, confirmation transport, cloud integration, model routing and event logging were extended in this implementation. The reference research and archive were consulted without importing their implementation. AI assistance was used in code, tests and report drafting; the team verifies the outcomes and records individual contributions.

# Chapter 4. System measurement and testing

## 4.1 Test environment

Windows with CPython 3.10, PlatformIO 6.1.19 and a Next.js production build. The V2.1 evaluation uses 169 development cases, 41 diagnostic cases and 60 separately authored fixed evaluation cases. The latter were committed before implementation and run against the base V2 checkout and the release-candidate code. Device execution is simulated during these trials. Pairwise transport and provider failures use test doubles.

## 4.2 Results

Use the measured data and raw per-command results in the [performance report](../benchmark/PERFORMANCE_REPORT.md). The automated backend tests and firmware builds check software outcomes. Insert actual serial, live CoreIOT alarm and voice trials after recording them.

The [V3.1.1 result tables](../benchmark/V311_RESULTS.md) list the exact-plan denominators and simulated run timing. The [historical hardware inventory](../evidence/EVIDENCE_INDEX.md#historical-sqlite-inventory) records sample coverage and observation history. Insert the labeled synthetic confusion matrix from the appendix and replace the physical T09 and T14 placeholders only after measuring those paths.

## 4.3 Evaluation

The corpus tests known bilingual vocabulary, scoped follow-ups, compound plans and invalid requests. It contains template variations and cannot establish accuracy on unrestricted production voice requests. Physical sensor-to-dashboard, hardware ACK, cloud RPC, voice P95, ESP-NOW loss and OTA duration have separate capture procedures.

# Chapter 5. Conclusion and future work

The implementation provides a validated local control path with optional cloud planning, an event dashboard and code for three ESP32 targets. Required verification includes a real two-room deployment, actual notification delivery, transaction timing, a paired voice test, OTA recovery and training from physical observations. Optional course elements include BLE, Tasmota and Modbus hardware.

Local control and Environmental AI can operate without WAN. CoreIOT, OTA package download and the linked voice service depend on their external services. The desktop demo uses Manual Mic with Wake Word disabled. OTA recovery uses USB. The [evidence index](../evidence/EVIDENCE_INDEX.md) records owner-confirmed operation, archived successes and failures, and checks blocked while boards are disconnected.

# Chapter 6. Source code user guide

Use the [repository README](../../README.md) for environment setup and launch commands. Read the [hardware guide](../hardware/WIRING_AND_FLASH.md) for pin verification and USB deployment, [XiaoZhi setup](../setup/XIAOZHI.md) for voice, and [CoreIOT setup](../../coreiot/README.md) for tenant integration.

Run [Windows AI collection, fitting and deployment](../setup/LOCAL_ENVIRONMENT_AI_VI.md) after the hardware gateway is live. Follow [the OTA setup and supervised demonstration](../../coreiot/ota/README.md) for firmware management.

# References

Insert [References](REFERENCES.md).

# Appendix

Attach the [evidence index](../evidence/EVIDENCE_INDEX.md), raw benchmark outputs, hardware wiring records, device logs, sanitized tenant exports and demo timestamps.
