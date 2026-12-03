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
Smart-Home-IoT/
├── README.md                                  # Project overview, structure, and setup instructions
├── .gitignore                                 # Git ignore rules for Python, Node.js, and firmware builds
├── gateway/                                   # Local IoT Gateway: FastAPI + TinyRAG + MCP + CoreIoT
│   ├── .env.example                           # Environment variable template (simulator, serial port, CoreIoT)
│   ├── requirements.txt                       # Python dependencies for the gateway
│   ├── config/
│   │   └── devices.yaml                       # Room/device registry, aliases, RPCs, and default FAISS scenes
│   ├── data/
│   │   └── faiss_index/                       # Local FAISS vector store (KB index + custom scenes)
│   ├── app/
│   │   ├── main.py                            # FastAPI entry point (REST API for dashboard, TinyRAG & QR scan)
│   │   ├── mcp_server.py                      # FastMCP stdio server exposing smart home tools
│   │   ├── schemas.py                         # Pydantic models (telemetry, intents, scenes, QR payload)
│   │   ├── tinyrag/
│   │   │   ├── orchestrator.py                # Staged TinyRAG pipeline (FAISS -> Buffer -> PIR -> DHT20)
│   │   │   └── faiss_memory.py                # Bilingual embedder, Buffer Window, Session & KB FAISS stores
│   │   └── iot/
│   │       ├── device_simulator.py            # Software simulator for Living Room & Bedroom YoloUNO nodes
│   │       ├── serial_bridge.py               # USB Serial bridge (with MOCK_SERIAL=true simulator fallback)
│   │       ├── coreiot_mqtt.py                # CoreIoT Gateway MQTT client (telemetry, connect, RPC)
│   │       └── coreiot_rpc.py                 # CoreIoT REST API client for outbound RPC execution
│   ├── xiaozhi_plugin/
│   │   └── smart_home_gateway/                # Native py-xiaozhi MCP external plugin package
│   │       ├── manifest.json                  # Plugin metadata and tool declarations
│   │       └── plugin.py                      # Zero-dependency bridge to FastAPI + TinyRAG
│   ├── scripts/
│   │   └── generate_qr_codes.py               # Generator for printable node provisioning QR PNGs
│   └── tests/
│       └── test_pipeline.py                   # Unit & integration tests for FastAPI, TinyRAG/FAISS & MCP
├── web-dashboard/                             # Local monitoring, control & QR scanner UI (Next.js)
│   ├── package.json                           # Frontend dependencies and scripts
│   ├── next.config.mjs                        # Next.js configuration
│   ├── tsconfig.json                          # TypeScript configuration
│   └── src/
│       ├── app/
│       │   ├── layout.tsx                     # Root HTML layout
│       │   ├── globals.css                    # Responsive dashboard & modal styling
│       │   └── page.tsx                       # Main dashboard, TinyRAG chat, scenes & reasoning feed
│       ├── components/
│       │   ├── RoomCard.tsx                   # Real-time sensor card, switches, RGB & simulator triggers
│       │   └── QrScanner.tsx                  # Webcam & PNG upload QR scanner for node provisioning
│       └── lib/api.ts                         # Typed HTTP client for FastAPI Gateway endpoints
├── firmware/                                  # Embedded C++ firmware for ESP32 boards (PlatformIO)
│   ├── coordinator_wroom/
│   │   └── coordinator_wroom.ino              # ESP32-WROOM USB-to-ESP-NOW bridge (with GPIO 2 LED mock mode)
│   ├── node_living_room/
│   │   └── node_living_room.ino               # YoloUNO Living Room node (DHT20, PIR, Light, Fan, LED/Relay)
│   └── node_bedroom/
│       └── node_bedroom.ino                   # YoloUNO Bedroom node (DHT20, PIR, Fan, NeoPixel RGB LED)
└── docs/                                      # Documentation and course deliverables
    ├── architecture_diagram.png               # System architecture diagram
    ├── qr_codes/                              # Printable QR codes for node auto-provisioning
    │   ├── node_kitchen.png                   # Sample Kitchen YoloUNO provisioning QR code
    │   └── node_office.png                    # Sample Study Office YoloUNO provisioning QR code
    └── report/                                # Project proposal and final report
```

## Clone Repository
```bash
git clone https://github.com/trun106/Smart-Home-IoT.git
```

Or using SSH:
```bash
git clone git@github.com:trun106/Smart-Home-IoT.git
```

## HOW TO SETUP AND RUN

### 1. Local IoT Gateway (FastAPI + TinyRAG + FAISS)
Use **Python 3.10–3.12** (recommended `python3.11` on macOS):
```bash
cd Smart-Home-IoT/gateway
python3.11 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env            # Defaults to MOCK_SERIAL=true (no hardware required)
```

Run the FastAPI Gateway:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Interactive API docs: `http://127.0.0.1:8000/docs`
- *(Note: Restart `uvicorn` after editing `config/devices.yaml` so FAISS rebuilds its knowledge base.)*

Run unit & integration tests (no hardware required):
```bash
pytest tests/test_pipeline.py -v
```

*(Optional)* Regenerate printable QR codes in `docs/qr_codes/`:
```bash
python scripts/generate_qr_codes.py
```

### 2. XiaoZhi Voice Interface (`py-xiaozhi` Simulation)
Clone `py-xiaozhi` in a sibling directory outside `Smart-Home-IoT/`:
```bash
git clone https://github.com/huangjunsen0406/py-xiaozhi.git
cd py-xiaozhi
```
On macOS, install audio dependencies and sync with `uv` (or a Python 3.10–3.12 `venv`):
```bash
brew install portaudio opus ffmpeg
uv sync --extra gui
```
1. **Load the Smart-Home MCP Plugin** into `py-xiaozhi`:
   - **GUI:** Run `uv run python main.py`, open **Settings → MCP Tools → Import Folder**, and select `Smart-Home-IoT/gateway/xiaozhi_plugin/smart_home_gateway`.
   - **Or via Terminal (macOS):**
     ```bash
     mkdir -p "$HOME/Library/Application Support/py-xiaozhi/mcp_plugins"
     cp -R /path/to/Smart-Home-IoT/gateway/xiaozhi_plugin/smart_home_gateway "$HOME/Library/Application Support/py-xiaozhi/mcp_plugins/"
     ```
2. **Restart `py-xiaozhi`** (`uv run python main.py`) so it advertises `smarthome.*` tools on startup, then pair the 6-digit device code on [xiaozhi.me](https://xiaozhi.me).
3. On the [xiaozhi.me](https://xiaozhi.me) Console, set your Agent's **TTS Voice** and **System Prompt** to **Vietnamese** or **English** (default is Chinese).

### 3. Local Web Dashboard (Next.js)
```bash
cd Smart-Home-IoT/web-dashboard
npm install
npm run dev
```
Open `http://localhost:3000` in your browser to:
- Monitor live room telemetry (DHT20, PIR, Light) and toggle devices (`fan`, `led`, Bedroom NeoPixel `rgb_led`)
- Send natural-language commands via the **TinyRAG** bar, trigger or teach **FAISS Semantic Scenes**, and inspect the live **TinyRAG Reasoning Feed**
- Click **Scan QR / Add Node** to provision new nodes via webcam or by uploading `docs/qr_codes/node_kitchen.png`

### 4. ESP32 Firmware (PlatformIO — Coordinator & Room Nodes)
1. Open the firmware projects under `firmware/` using **PlatformIO** (VS Code extension or `pio` CLI).
2. Flash `coordinator_wroom` onto the **ESP32-WROOM** and connect it to the laptop via USB, then set `MOCK_SERIAL=false` and `SERIAL_PORT=...` in `gateway/.env`.
3. Flash `node_living_room` and `node_bedroom` onto the two **YoloUNO (ESP32-S3)** boards, updating the coordinator's MAC address in each project before uploading.
