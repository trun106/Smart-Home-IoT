# Smart-Home-IoT release implementation report

## V2.1 baseline

**Readiness**: `READY_FOR_LAB_VERIFICATION`. Report and demo materials are prepared. Submission requires the physical, tenant and voice evidence described below.

## Audit of V2

The V2 baseline is `9aaca23` on `feature/smart-home-v2`. The branch was clean at the start and the remote pointed to that same commit. V2 already had serial and CoreIOT Gateway adapters, a real configurable HTTP model client, a local fitted anomaly model pipeline, and an authenticated CoreIOT HTTPS firmware client. Tests used simulated hardware, MQTT and model responses. T11–T13 had tenant recipes and predicate tests. The earlier 41-case result traced to vocabulary rejections and incomplete query, scope and condition handling. Audit details and the names of all failed baseline cases are in [AI error analysis](AI_ERROR_ANALYSIS.md).

The audit also found that MQTT commands queued during a connection transition could outlive that session, node restart could leave prior readings and outputs visible as current, and completion caches were count-bounded with no expiration. The room ACK confirms firmware output state. Visual observation or independent measurement of a separately connected actuator is the evidence for physical action.

## Changes

- **Assistant.** Normalizes accents, clear alias typos and courtesy phrases. Resolves registered room/device combinations, retains per-conversation pronouns and supports group commands, sensor reads, mixed clauses and one-shot conditions. Validates all action capabilities before dispatch. Rejects negation, deferred actions, dangerous instructions and ambiguous scope. The optional model proposes one bounded JSON/function plan and must preserve targets, action, supported conditions and RGB parameters. Route and stage timings are exposed in the dashboard response.
- **Transport and cloud.** Serial tracks node and coordinator boot epochs, rejects stale frames/ACKs, and expires in-flight work when a node or coordinator restarts. Same-device commands serialize. Independent explicit-room groups can execute concurrently with reported per-room outcomes. MQTT clears stale queued RPCs on reconnect and re-announces children. De-duplication is bounded and in memory for up to 120 seconds. Reboots and ambiguous timeouts still require physical state reconciliation.
- **Release.** Lab scripts support simulator, hardware and live CoreIOT modes. Hardware uses an explicit verified USB port and listens for version-1 firmware and two room nodes. CI runs backend, dashboard and four firmware builds. The coordinator OTA targets embed distinct versions and publish progress. Package creation checks the ESP image marker, version and size, then emits SHA-256.

## Verification

| Area | Completed check and remaining evidence |
|---|---|
| Firmware | All four builds passed. WROOM 2.1.0 and 2.1.1 each used 52,260 bytes static RAM and 793,225 bytes flash. Each YoloUNO target used 45,524 bytes static RAM and 707,785 bytes flash. The generic PlatformIO targets and minimum flash requirements are in the hardware guide. |
| OTA | Built images independently identify versions 2.1.0 and 2.1.1. Each binary was 799,808 bytes and below the 1,310,720-byte slot limit. The SHA-256 and malformed-image checks passed for the packager. Physical CoreIOT assignment, failed transfer and actual boot are pending. |
| Tests | 23 backend tests cover serial ACK/timeout, restart and late ACK, MQTT reconnect, role and session checks, model grounding, cloud timeout, OTA packaging and bilingual XiaoZhi structured calls. Dashboard production build and TypeScript check passed. |
| Hardware | Passive discovery found Bluetooth ports and no USB coordinator identity. Simulator HTTP preflight passed. Hardware mode exited without entering simulator mode. |
| CoreIOT | MQTT Gateway protocol reviewed against the documentation. Application callback, reconnect, replay, and RuleChain predicates tested locally. Child devices, notification delivery and tenant exports need a live tenant. |
| Voice | stdio MCP and the pinned desktop adapter were tested at the tool/API boundary. Microphone, speaker, live pair and physical ACK timing still need a paired client. |
| Local AI | Configurable fitted anomaly scoring runs at the gateway and publishes model events. Training and validation on representative real data and on-device TinyML evidence remain open. |
| Benchmark | [Performance report](benchmark/PERFORMANCE_REPORT.md), with fixed and diagnostic splits, per-command predictions and phase latencies. |

## Lab and submission

Follow the [hardware setup](HARDWARE_SETUP_VI.md) to confirm the USB data link, DHT20 pins and the correct MOSFET/relay driver connections for loads. Then run the [lab workflow](LAB_VERIFICATION_GUIDE_VI.md), [CoreIOT procedure](COREIOT_SETUP_VI.md), [XiaoZhi procedure](XIAOZHI_SETUP_VI.md) and [OTA trial](../coreiot/ota/README.md). Keep tenant credentials and private firmware builds local.

Use the [full grading matrix](FINAL_GRADING_ASSESSMENT.md), [evidence index](evidence/EVIDENCE_INDEX.md), [report draft](report/REPORT_DRAFT.md) and [demo script](demo/DEMO_SCRIPT.md). Team metadata, tenant artifacts, screenshots, physical verification and final demo timestamps are still needed. Save the filled Word template and export the final PDF after evidence is collected.

The source candidate is `3b72f30`, based on `9aaca23`. The final feature-branch head also contains the measurements and assessment. `git log --oneline 9aaca23..HEAD` shows the sequence.
## V2.2 targeted release

The complete ordered plan contract covers every read and action. A read failure stops dependent steps and reports the skipped operation. Named queries use fresh telemetry and carry sensor, scope, values and sample times to the dashboard, MCP and evaluator. Bare observations request clarification, while compound requests and a confirmed same-session last-on reference can execute through the existing local path. The same command registry and ACK service guard structured controls, scenes and cloud RPC.

OTA rejects downgrades, waits for both peers before confirming a new image and checks radio restoration. All four firmware configurations and both coordinator manifests passed locally; physical interruption, USB recovery and tenant confirmation remain in the OTA acceptance checklist. Both dashboard checks and simulator startup passed. The local backend has 40 passing tests.

The tenant rollout now specifies child devices and attributes, widget/RPC configuration, RuleChain alarms, supervised fan automation, recipient-controlled delivery and reconnect evidence. [CoreIOT setup](COREIOT_SETUP_VI.md). The pinned XiaoZhi loader, stdio negotiation and tool-level integration are exercised independently of pairing and live audio. [XiaoZhi setup](XIAOZHI_SETUP_VI.md).

V2.2 remains **READY_FOR_LAB_VERIFICATION**. No USB ports or provider/tenant credentials were available during the release checks. Keep the original V2.1 frozen dataset and results with the new [acceptance evaluation](benchmark/PERFORMANCE_REPORT.md). Phase and criterion evidence from physical runs goes into the [staged lab records](LAB_VERIFICATION_GUIDE_VI.md). The [audit response](INDEPENDENT_AUDIT_RESPONSE.md) maps each finding to its fix, regression and remaining evidence.
