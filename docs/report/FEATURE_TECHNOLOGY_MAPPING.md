# Feature to technology mapping

| Feature | Behavior | Technology | Source | Report |
|---|---|---|---|---|
| F01 | Room nodes sample and report telemetry over ESP-NOW | T06 | firmware/common/room_node.h | 3.1–3.3 |
| F02 | Gateway validates, dispatches and correlates firmware ACKs | T08, T15 | gateway/app/services/commands.py, gateway/app/iot | 3.4, 3.6 |
| F03 | Coordinator serves a private monitoring/control interface | T07 | firmware/coordinator_wroom/main.cpp | 3.2.2 |
| F04 | Next.js monitors rooms, controls outputs and displays persisted events | T10, N06 | web-dashboard/src, gateway/app/storage/events.py | 3.4, 3.7 |
| F05 | CoreIOT child-device monitoring and two-way RPC | T08, T11, T15 | gateway/app/iot/coreiot_mqtt.py, coreiot | 3.6.1 |
| F06 | Cloud threshold, inactivity and occupied-room alarms with notification delivery | T12, T13 | coreiot/rulechains, coreiot/notifications | 3.6.2 |
| F07 | Bilingual deterministic and optional cloud language-model control | N01 | gateway/app/ai | 3.5, 3.7 |
| F08 | Voice tools for control, sensors, scenes and events | N02 | gateway/app/mcp_server.py, gateway/xiaozhi_plugin | 3.7 |
| F09 | Trained environmental anomaly scoring on the local gateway | T09, N06 | gateway/app/ai/environment.py, ai/training | 3.5 |
| F10 | HTTPS OTA for coordinator using a CoreIOT-assigned package | T14 | firmware/coordinator_wroom/ota.h | 3.6.3 |
| F11 | Hardware data capture and ESP32-S3 linear inference export | T04, T05 | ai/training/tinyml.py, firmware/common/room_node.h | 3.5 |
