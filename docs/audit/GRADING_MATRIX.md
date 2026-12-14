# Baseline grading matrix

| ID | Requirement | Points | Baseline status | Source or missing component | Acceptance evidence |
|---|---|---:|---|---|---|
| T01 | I2C sensor on Tasmota | 0.5 | NOT_IMPLEMENTED | Tasmota device absent | Device config and I2C telemetry |
| T02 | Modbus RS485 sensor | 1 | NOT_IMPLEMENTED | RS485 hardware absent | Register request and sensor reading |
| T03 | BLE sensor link | 1.5 | NOT_IMPLEMENTED | BLE sensor absent | Two peers and live reading |
| T04 | Device TinyML inference | 1 | NOT_IMPLEMENTED | Firmware/model absent | On-board inference and resource log |
| T05 | Data, training and TinyML export | 1 | NOT_IMPLEMENTED | Dataset/tooling absent | Real collection, split and embedded export |
| T06 | ESP-NOW | 1.5 | NOT_IMPLEMENTED | firmware sketches | Multi-board packets and loss count |
| T07 | On-device web server | 1 | NOT_IMPLEMENTED | firmware sketches | Local browser and confirmed output |
| T08 | Local IoT Gateway | 1 | PARTIAL | gateway/app/iot | USB hardware through CoreIOT RPC |
| T09 | Gateway AI | 1 | NOT_IMPLEMENTED | No trained sensor detector | Fit, inference and cloud event |
| T10 | Local monitoring/control | 1 | PARTIAL | web-dashboard | Browser and confirmed physical operation |
| T11 | CoreIOT template/dashboard | 1 | NOT_IMPLEMENTED | Cloud artifacts absent | Live tenant dashboard and widget RPC |
| T12 | CoreIOT RuleChain | 1 | NOT_IMPLEMENTED | RuleChain absent | Live RuleChain execution |
| T13 | Threshold notifications | 0.5 | NOT_IMPLEMENTED | Delivery absent | Threshold and delivered alert |
| T14 | OTA | 2 | NOT_IMPLEMENTED | Firmware updater absent | Version change and interrupted update rehearsal |
| T15 | CoreIOT Gateway sync | 2 | NOT_IMPLEMENTED | MQTT placeholder | Gateway with child reconnect and RPC |
| N01 | LLM assistant | 1 | NOT_IMPLEMENTED | Rule-based TinyRAG | Real model and confirmed action |
| N02 | Voice/audio | 1 | PARTIAL | MCP tool adapter | Recorded microphone-to-speaker demo |
| N03 | LVGL | 1 | NOT_IMPLEMENTED | Display absent | Device screen demonstration |
| N04 | Device GPU AI | 1 | NOT_IMPLEMENTED | GPU deployment absent | Device GPU inference log |
| N05 | Custom mobile app | 1 | NOT_IMPLEMENTED | App absent | Installed app demo |
| N06 | Event dashboard | 1 | PARTIAL | In-memory assistant feed | Detected and persisted event in UI |
| N07 | Self-hosted ThingsBoard | 1 | NOT_IMPLEMENTED | Deployment absent | Local instance and device evidence |

Baseline grade-ready technology evidence totals **0 raw / 0 capped**. Official caps are 8 technology, 1 advanced and 2 report, with an overall maximum of 10.
