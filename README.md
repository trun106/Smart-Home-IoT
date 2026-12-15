# Smart-Home-IoT V2.2

A two-room smart-home course project with YoloUNO ESP32-S3 nodes, an ESP32-WROOM coordinator, a local gateway and cloud integration. The gateway validates commands and reports success after firmware confirms the output. Simulation and hardware modes are selected explicitly.

## Lab release candidate

V2.2 validates complete ordered plans, checks named sensor freshness and records each lab run separately. See the [independent audit response](docs/INDEPENDENT_AUDIT_RESPONSE.md), [grading assessment](docs/FINAL_GRADING_ASSESSMENT.md) and [deployment verification guide](docs/LAB_VERIFICATION_GUIDE_VI.md).

The lab workflow checks the transport mode, serial protocol and child-node readiness and writes a JSON result. Follow [Vietnamese hardware setup](docs/HARDWARE_SETUP_VI.md) before selecting a real port. The [lab guide](docs/LAB_VERIFICATION_GUIDE_VI.md) covers evidence capture for [CoreIOT](docs/COREIOT_SETUP_VI.md), [XiaoZhi](docs/XIAOZHI_SETUP_VI.md) and [OTA](coreiot/ota/README.md).

```powershell
.\scripts\verify_lab.ps1 -Mode simulator
python scripts/check_hardware.py
.\scripts\verify_lab.ps1 -Mode hardware -Port $Coordinator
.\scripts\verify_lab.ps1 -Mode live-coreiot -Port $Coordinator
```

Set `$Coordinator` to the verified USB port. See the [implementation report](docs/FINAL_IMPLEMENTATION_REPORT.md), [acceptance checklist](docs/FINAL_ACCEPTANCE_CHECKLIST.md) and [grading matrix](docs/FINAL_GRADING_ASSESSMENT.md) for remaining submission requirements.

## Start the simulator

From the repository root with Python 3.10–3.12 and Node.js installed:

```sh
python -m venv .venv
```

On Windows PowerShell, run `.\.venv\Scripts\Activate.ps1`. On macOS or Linux, run `source .venv/bin/activate`.

```sh
python -m pip install -r gateway/requirements.txt
python scripts/start_gateway.py simulator
```

With uv, you can instead run `uv run --python 3.10 --with-requirements gateway/requirements.txt python scripts/start_gateway.py simulator` from the root.

Open `http://127.0.0.1:8000/docs` for the API. In another terminal:

```sh
cd web-dashboard
npm ci
npm run dev
```

Open `http://localhost:3000`. The simulator supplies temperature, humidity, motion, lights and fans. Try “Bật quạt phòng khách”, “Turn it off”, or “Show bedroom temperature”. The dashboard displays simulator mode. QR provisioning adds simulated nodes. The browser uses a per-page session for conversational context.

## Run with hardware

1. Verify the board revision, available flash, sensor wiring, pin choices and peer MACs. Configure the three boards using the [hardware and flashing guide](docs/hardware/WIRING_AND_FLASH.md).
2. Install PlatformIO 6.1.19 and build from the root with `pio run -d firmware`. Flash each board using the corresponding PlatformIO environment.
3. Copy `gateway/.env.example` to `gateway/.env`. Set `GATEWAY_OPERATOR_TOKEN` or `GATEWAY_ADMIN_TOKEN` to a distinct random value of at least 24 characters. Configure `SERIAL_PORT` there or pass the confirmed device port with `--serial-port`.
4. Run `python scripts/start_gateway.py hardware`. The gateway opens loopback only. In the dashboard, enter the token under **Gateway access**. Confirmed hardware states appear after valid telemetry and ACKs. The independent embedded web interface is available on the coordinator's maintenance AP.
5. For CoreIOT, create a cloud Gateway device and use TLS. Follow the [tenant setup](coreiot/README.md). The repository includes control/telemetry specifications and RuleChain recipes. Tenant exports are captured from the deployed platform.
6. For the optional assistant provider, set `LLM_BASE_URL`, `LLM_MODEL` and, where required, `LLM_API_KEY`. Use HTTPS for remote providers and HTTP only on loopback. Choose `LLM_OUTPUT_MODE=tool` when the provider supports function calling. The response trace exposes route, model calls and timings. A local Ollama server uses its `/v1` compatibility endpoint. Keep access keys in the gateway environment and follow the [provider compatibility procedure](docs/setup/CLOUD_LLM.md). [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)
7. For voice tools, use the [XiaoZhi setup and voice matrix](docs/setup/XIAOZHI.md). The local API and deterministic command path remain available when the Internet is disconnected.

## Checks and evidence

```sh
cd gateway
python -m pytest -q
```

The dashboard supports `npm run build` and `npm exec -- tsc --noEmit --incremental false`. The [benchmark instructions](benchmarks/README.md) reproduce the simulator comparison. [Local sensor AI](ai/README.md) covers real-data collection, fitting and embedded export.

| Document | Scope |
|---|---|
| [Architecture and protocol](docs/architecture/SYSTEM.md) | Data, command and evidence flows |
| [Implementation report](docs/FINAL_IMPLEMENTATION_REPORT.md) | Completed work, results and deployment dependencies |
| [Grading assessment](docs/FINAL_GRADING_ASSESSMENT.md) | All T01–T15 and N01–N07 |
| [Report draft](docs/report/REPORT_DRAFT.md) | Six chapters and submission metadata |
| [Demo script](docs/demo/DEMO_SCRIPT.md) | Eight-minute live sequence |
| [Hướng dẫn tiếng Việt](docs/USER_GUIDE_VI.md) | Local setup and verification |

## Team

| Full name | Student ID |
|---|---|
| Pending | Pending |
| Pending | Pending |

The team records actual contributions in the [assignment table](docs/report/TASK_ASSIGNMENT_TEMPLATE.md).
