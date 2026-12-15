# System design

```mermaid
flowchart LR
  subgraph rooms [YoloUNO room nodes]
    sensors[DHT20, PIR, light ADC] --> room[Room firmware]
    room --> outputs[Fan driver, LED or RGB]
  end
  room <-->|Encrypted ESP-NOW data and ACK| coordinator[Yolo UNO ESP32-S3 coordinator]
  coordinator <-->|Versioned JSON lines over USB| gateway[FastAPI gateway]
  local[Embedded maintenance browser] <-->|Private soft AP| coordinator
  dashboard[Next.js dashboard] <-->|REST| gateway
  voice[XiaoZhi desktop plugin or MCP bridge] <-->|Validated tools| gateway
  gateway <-->|MQTT child telemetry and RPC| cloud[CoreIOT]
  gateway --> sqlite[SQLite event history]
  gateway --> detector[Local environmental detector]
  detector --> gateway
  gateway <-->|Optional validated JSON plans| model[Configured language model]
  coordinator -.->|Optional assigned HTTPS firmware| cloud
```

## Functional decomposition

```mermaid
flowchart TD
  home[Smart home] --> sense[F01 Sense and report]
  home --> control[F02 Confirm output]
  home --> interface[F03/F04 Embedded and PC interfaces]
  home --> remote[F05/F06 Cloud synchronization and alarms]
  home --> assist[F07/F08 Assisted control and voice]
  home --> maintenance[F09/F10/F11 Detection, OTA and TinyML]
  sense --> acq[Sample and validate]
  sense --> radio[Transport and track freshness]
  control --> registry[Validate capability and command ID]
  control --> confirm[Wait for node application ACK]
  remote --> events[Evaluate rule and notify]
```

## Feature layers

| Layer | Input | Output |
|---|---|---|
| Sensors and actuation | DHT20 I2C, PIR digital, light ADC, validated commands | Samples and output state |
| ESP-NOW and serial | Node boot nonce, sequence, paired MAC and key | Gateway telemetry and application ACK |
| Gateway | YAML capabilities and typed input | Confirmed state, events, local/cloud API |
| Intelligence | Session context and sensors | Guarded plans, alerts and anomaly scores |
| Interfaces | Gauge values, status, command response | Web, voice and CoreIOT charts |

## Command and data contracts

```mermaid
sequenceDiagram
  participant UI as Dashboard / MCP / CoreIOT
  participant GW as Gateway
  participant W as Coordinator
  participant N as Room node
  UI->>GW: Room, device, action and parameters
  GW->>GW: Validate capabilities, dedupe and queue
  GW->>W: command with correlation by command ID
  W->>N: Encrypted ESP-NOW frame for current boot
  N->>N: Validate, apply output and cache result
  N-->>W: Application ACK with output state
  W-->>GW: Serial ACK with same command ID
  GW-->>UI: Confirmed result or explicit failure
```

The compact packed payload is shared by all three builds. It stays under the ESP-NOW v1 payload limit. Heartbeat and telemetry have a shared per-node sequence counter and boot nonce. The coordinator checks peer MAC, node ID, sequence and boot. Its receive callback only enqueues a fixed record. The main loop parses serial commands and runs a bounded retry schedule. Nodes cache recent ACKs to avoid repeat application within that retry window.

Serial frames are UTF-8 JSON lines with `v:1`. Room/node pairs are fixed by the registry. The protocol supports `registration`, `heartbeat`, `telemetry`, `offline`, `command`, `ack` and `error`. A coordinator heartbeat has `node_id:"coordinator"`. Registration identifies flashed peers; QR labels are used for simulated provisioning. A separate physical pairing workflow is pending.

```json
{"v":1,"type":"command","command_id":"0123456789abcdef0123456789abcdef","node_id":"node_living_room","room":"living_room","device":"fan","action":"on","params":{}}
{"v":1,"type":"ack","command_id":"0123456789abcdef0123456789abcdef","node_id":"node_living_room","room":"living_room","device":"fan","ok":true,"state":true}
```

A successful ACK confirms the firmware's output state. Independent physical operation needs separate feedback or an observed actuator test. Timed-out operations may still have applied if the acknowledgement was lost. Check fresh telemetry before retrying from a different client. The gateway applies absolute set operations and records pending, dispatched and terminal state in SQLite. Idempotency entries live in process and use a bounded cache.
