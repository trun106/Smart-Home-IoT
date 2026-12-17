<img width="468" height="19" alt="image" src="https://github.com/user-attachments/assets/706b7425-974d-45e9-8b56-462e42cfd813" /># Smart-Home-IoT V3.1.1

A two-room smart-home course project with three OhStem Yolo UNO ESP32-S3 boards, one USB coordinator and two room nodes, a local gateway and cloud integration. The gateway validates commands and reports success after firmware confirms the output. Simulation and hardware modes are selected explicitly.

## Lab release candidate

V3.1.1 adds model lifecycle, held-out evaluation, Environmental AI monitoring and coordinator OTA recovery reporting. It includes the GPIO, CoreIOT and dashboard fixes from V3.1.0. Readiness is **READY_FOR_LAB_VERIFICATION**. The three production boards were disconnected during V3.1.1 verification. [Release notes](docs/FINAL_RELEASE_NOTES.md) · [Grading assessment](docs/FINAL_GRADING_ASSESSMENT.md) · [Acceptance boundaries](docs/KNOWN_LIMITATIONS.md)

Use [the Windows Environmental AI workflow](docs/setup/LOCAL_ENVIRONMENT_AI_VI.md) to collect three labeled sessions, train and deploy a model. Use the [Vietnamese OTA runbook](coreiot/ota/README.md) for supervised coordinator updates. The local dashboard's **Coordinator firmware maintenance** section reports USB-observed status. The update action lives on the authenticated coordinator maintenance AP.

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

Use the [three-board pin map](docs/hardware/FINAL_PIN_MAP.md) and [Vietnamese Windows setup](docs/HARDWARE_SETUP_VI.md). Connect each board when prompted. The setup reads the ESP32-S3 ROM MAC and flash size, and generates the private deployment files. The flashing tool matches each role before upload and verifies the port and firmware after USB re-enumeration.

Create both virtual environments with Python 3.10. PlatformIO 6.1.19 requires Uvicorn below 0.41, while the gateway pins 0.54.0. The setup and flash scripts select the firmware interpreter for PlatformIO and esptool.

```powershell
python -m venv .venv
python -m venv firmware/.venv
& .\.venv\Scripts\python.exe -m pip install -r gateway/requirements.txt
& .\firmware\.venv\Scripts\python.exe -m pip install -r firmware/requirements.txt
npm.cmd --prefix web-dashboard ci
npm.cmd --prefix web-dashboard run build
& .\.venv\Scripts\python.exe scripts/check_hardware.py
& .\.venv\Scripts\python.exe scripts/setup_hardware.py
& .\.venv\Scripts\python.exe scripts/flash_all.py
$Coordinator = Read-Host 'Confirmed coordinator COM port'
.\scripts\verify_lab.ps1 -Mode hardware -Port $Coordinator
.\scripts\start_smarthome.ps1
```

The primary environments are `coordinator_yolouno`, `node_living_room`, `node_bedroom` and `coordinator_yolouno_ota_next`. Provisioning stores private firmware and role settings in `firmware/common/config.local.h` and `firmware/deployment.local.json`. Flashing updates `gateway/.env`. Enter the operator token under **Gateway access** in the local dashboard. The embedded maintenance AP is **SmartHome-Coordinator**, with its status page at **192.168.4.1**.

Use [CoreIOT](docs/COREIOT_SETUP_VI.md), [Cloud LLM](docs/setup/CLOUD_LLM.md), [XiaoZhi desktop](docs/XIAOZHI_SETUP_VI.md) and [ESP32-S3 OTA](coreiot/ota/README.md) for optional live integrations. The passive preflight performs no output trials. Run `python scripts/test_actuators.py` only when an operator can observe each load.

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
| Vũ Quang Trung | 2453343 |
| Nguyễn Lê Quang Trực | 2453347 |

The team records actual contributions in the [assignment table](docs/report/TASK_ASSIGNMENT_TEMPLATE.md).
