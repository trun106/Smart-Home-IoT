# Smart-Home-IoT V2 implementation report

## Starting point and delivered changes

The branch starts at `ba738a6` from a clean checkout. The repository already had a simulator, FastAPI, TinyRAG/FAISS, MCP and a Next.js dashboard. Firmware and CoreIOT adapters were placeholders. Hardware mode initialized simulated readings and treated serial dispatch as success. The [baseline audit](audit/BASELINE_AUDIT.md) records the original eight passing tests and dashboard build.

V2 adds a shared ESP-NOW packet, configured encrypted peers, room sensing and output firmware, a WROOM serial bridge and a private web interface. The gateway validates actions against the registry, queues them, correlates application ACKs, retries boundedly and stores command and telemetry events in SQLite. Hardware state is populated from verified messages. Hardware peer enrollment requires MACs and keys. QR provisioning remains simulator-only.

The CoreIOT integration implements MQTT Gateway child registration, telemetry/attributes, reconnect and buffer handling, and two-way child RPC. Platform dashboard and RuleChain configuration follow the tenant recipes. The coordinator can retrieve assigned firmware over HTTPS and verify SHA-256 before activation. Real CoreIOT, notification and OTA evidence require an authorized tenant and configured devices.

The dashboard adds telemetry history, event filtering, cloud status and confirmation feedback. Bilingual deterministic routing handles ordinary requests offline; an optional provider proposes one schema-validated plan. XiaoZhi's stdio and desktop adapters use structured gateway calls. Data collection and fitting support gateway anomaly scores and optional ESP32-S3 TinyML export. The [architecture guide](architecture/SYSTEM.md) describes data and command flows.

## Verification

| Check | Outcome |
|---|---|
| ESP32-WROOM coordinator | PlatformIO build passed, 52,260 bytes static RAM and 792,981 bytes flash |
| Living room and bedroom ESP32-S3 | Both PlatformIO builds passed, each at 45,524 bytes static RAM and 707,785 bytes flash |
| Simulator launcher | Actual HTTP smoke test verified health and both room states |
| Backend | 15 V2 tests passed. Baseline and V2 suites cover simulator API, hardware serial ACKs with test doubles, timeout/retry, command dedupe, roles, session separation, MQTT children/RPC, provider mock, saved events and MCP |
| Dashboard | Next.js production build and standalone TypeScript checks passed |
| CoreIOT | MQTT Gateway payloads and RPC tests with a fake MQTT client; RuleChain predicates checked in Node |
| XiaoZhi | MCP tools exercised through the local API; desktop source contract pinned; microphone/speaker test pending |
| Assistant | 169-case regression and 41-case supplemental simulator results in [performance report](benchmark/PERFORMANCE_REPORT.md) |
| Physical lab | Only Bluetooth ports appeared in Windows serial discovery. USB ESP32 boards were unavailable for a physical trial |

## Grading and report readiness

The [grading assessment](FINAL_GRADING_ASSESSMENT.md) contains all 22 rubric items, their verification status and raw/capped verified scores. The [report draft](report/REPORT_DRAFT.md) follows the supplied six-chapter template. Team names, IDs, contribution shares, live evidence and demo URL are required for final DOCX/PDF and video submission. The [demo script](demo/DEMO_SCRIPT.md) and [acceptance checklist](FINAL_ACCEPTANCE_CHECKLIST.md) document the remaining physical and live service work.

## Reproduction and Git

Use `python scripts/start_gateway.py simulator` from a Python environment with `gateway/requirements.txt` installed. Run `npm ci` and `npm run dev` from `web-dashboard`. To use real devices, run `pio run -d firmware`, follow the [flash guide](hardware/WIRING_AND_FLASH.md), set gateway credentials and switch the launch argument to `hardware`. For exact tested inputs, see the [README](../README.md).

Branch `feature/smart-home-v2` starts from `ba738a6`. Code and submission materials are tracked in separate commits. Run `git log --oneline origin/main..HEAD` to list the changes and `git branch -vv` to show tracking. Deployment-only wiring, tokens and tenant exports are private or pending.
