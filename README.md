# Smart-Home-IoT
An AI-powered smart home IoT system combining voice control (XiaoZhi via MCP), a local FastAPI & TinyRAG gateway, multi-node ESP-NOW communication (YoloUNO & ESP32-WROOM), and cloud synchronization with CoreIoT.

## Team Members
| No. | Full Name | Student ID |
| :---: | :--- | :---: |
| 1 | | |
| 2 | | |

## Task Assignment
- 1 member manages GitHub, Local IoT Gateway (FastAPI + TinyRAG + MCP/XiaoZhi), and CoreIoT integration
- 1 member handles ESP-NOW firmware, hardware nodes (YoloUNO/ESP32-WROOM), and Local Web Dashboard (including QR auto-provisioning)
- Report & Demo: All members

| No. | Task | Assignee |
| :---: | :--- | :---: |
| 1 | Local wireless network: ESP-NOW communication between ESP32-WROOM Coordinator and YoloUNO room nodes (T06) | |
| 2 | Local IoT Gateway: FastAPI serial bridge, MQTT Gateway sync, and CoreIoT RPC handling (T08, T15) | |
| 3 | AI & Voice integration: MCP Server, XiaoZhi voice interface, and TinyRAG pipeline with YAML/FAISS/Pydantic (T09, N01, N02) | |
| 4 | Local Web Dashboard: real-time monitoring, manual control, and QR-code auto-provisioning (T10) | |
| 5 | CoreIoT Cloud: device templates, remote dashboards, RuleChain automation, and Email alerts (T11, T12, T13) | |
| 6 | Report and demo | All members |

## Project Structure
```text
smart-home-iot/
├── README.md                              # Project overview, structure, and setup instructions
├── .gitignore                             # Git ignore rules for Python, Node.js, and firmware builds
├── gateway/                               # Local IoT Gateway: FastAPI + TinyRAG + MCP + CoreIoT
│   ├── .env.example                       # Environment variable template (CoreIoT token, serial port)
│   ├── requirements.txt                   # Python dependencies for the gateway
│   ├── config/
│   │   └── devices.yaml                   # Device registry mapping rooms, intents, and CoreIoT RPCs
│   ├── data/
│   │   └── faiss_index/                   # Local FAISS vector store for memory and semantic rules
│   ├── app/
│   │   ├── main.py                        # FastAPI entry point (REST API for local dashboard & QR scan)
│   │   ├── mcp_server.py                  # FastMCP server exposing smart home tools to XiaoZhi
│   │   ├── schemas.py                     # Pydantic validation models (commands, telemetry, QR payload)
│   │   ├── tinyrag/
│   │   │   ├── orchestrator.py            # Context resolution (PIR -> DHT20 -> FAISS -> clarification)
│   │   │   └── faiss_memory.py            # Local embedding model and FAISS similarity search wrapper
│   │   └── iot/
│   │       ├── coreiot_mqtt.py            # CoreIoT Gateway MQTT client (telemetry, connect, RPC)
│   │       ├── coreiot_rpc.py             # CoreIoT REST API client for outbound RPC execution
│   │       └── serial_bridge.py           # USB Serial bridge between FastAPI and ESP32-WROOM
│   └── tests/
│       └── test_pipeline.py               # Unit tests for TinyRAG, YAML mapping, and Pydantic schemas
├── web-dashboard/                         # Local monitoring, control & QR scanner UI (Next.js)
│   ├── package.json                       # Frontend dependencies and scripts
│   └── src/
│       ├── app/page.tsx                   # Main local dashboard view
│       ├── components/
│       │   ├── RoomCard.tsx               # Real-time sensor display and manual control card
│       │   └── QrScanner.tsx              # Webcam QR code scanner for node auto-provisioning
│       └── lib/api.ts                     # HTTP client for FastAPI Gateway endpoints
├── firmware/                              # Embedded C++/Arduino firmware for ESP32 boards
│   ├── coordinator_wroom/
│   │   └── coordinator_wroom.ino          # ESP32-WROOM USB-to-ESP-NOW bridge (with GPIO 2 LED mock mode)
│   ├── node_living_room/
│   │   └── node_living_room.ino           # YoloUNO Living Room node (DHT20, PIR, Light, Fan, LED/Relay)
│   └── node_bedroom/
│       └── node_bedroom.ino               # YoloUNO Bedroom node (DHT20, PIR, Fan, NeoPixel RGB LED)
└── docs/                                  # Documentation and course deliverables
    ├── architecture_diagram.png           # System architecture diagram
    ├── qr_codes/                          # Printable QR codes for hardware node provisioning
    └── report/                            # Project proposal and final report
```

## Clone Repository
```bash
git clone [https://github.com/trun106/smart-home-iot.git](https://github.com/trun106/smart-home-iot.git)
```

Or using SSH:
```bash
git clone git@github.com:trun106/smart-home-iot.git
```

## HOW TO SETUP AND RUN

### 1. Local IoT Gateway (FastAPI + TinyRAG + MCP)
```bash
cd smart-home-iot/gateway
python3 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # Fill in your COREIOT_TOKEN, COREIOT_HOST, and SERIAL_PORT
```

Run the FastAPI Gateway:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Run unit tests (no hardware required):
```bash
pytest tests/test_pipeline.py
```

### 2. XiaoZhi Voice Interface (`py-xiaozhi` Simulation)
Clone `py-xiaozhi` in a sibling directory outside `smart-home-iot/`:
```bash
git clone [https://github.com/huangjunsen0406/py-xiaozhi.git](https://github.com/huangjunsen0406/py-xiaozhi.git)
cd py-xiaozhi
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```
1. Add the FastAPI MCP server entry to `py-xiaozhi/config/mcp_settings.json` pointing to `smart-home-iot/gateway/app/mcp_server.py`.
2. Start the client with `python main.py` and pair the 6-digit device code on the XiaoZhi web portal.

### 3. Local Web Dashboard (Next.js)
```bash
cd smart-home-iot/web-dashboard
npm install
npm run dev
```
Open `http://localhost:3000` in your browser to monitor room telemetry, control devices locally, or scan QR codes to provision new YoloUNO nodes.

### 4. ESP32 Firmware (Coordinator & Room Nodes)
1. Open the `.ino` files under `firmware/` using **Arduino IDE** or **PlatformIO**.
2. Flash `coordinator_wroom.ino` onto the **ESP32-WROOM** and connect it to the laptop via USB.
3. Flash `node_living_room.ino` and `node_bedroom.ino` onto the two **YoloUNO (ESP32-S3)** boards, updating the coordinator's MAC address in each sketch before uploading.
