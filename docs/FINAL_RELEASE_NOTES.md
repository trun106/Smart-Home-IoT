# V3.1.1 academic release candidate

## Final project lab pass

The three matched boards are online on ESP-NOW channel 11. The gateway measured 219 physical telemetry observations and reported both CoreIOT children online. The five offline benchmarks and supervised acceptance status are recorded in the [benchmark report](benchmark/FINAL_PROJECT_RESULTS.md) and [acceptance matrix](evidence/FINAL_PROJECT_ACCEPTANCE.md). See the [recording guide](demo/FINAL_DEMO_SCRIPT_VI.md) and [Word report insertions](report/FINAL_REPORT_INSERTIONS.md).

## Historical release-candidate notes

**READY_FOR_LAB_VERIFICATION**. V3.1.1 adds per-room model metadata, separately labeled holdouts, shape and provenance checks, authenticated Environmental AI status, score history and CoreIOT publication. The OTA worker gates activation on image verification and reports success after it receives new packets from both rooms on the working uplink channel. The dashboard reads actual OTA events from the existing SQLite store. Explicit conditional instructions and confirmed singular follow-ups work offline.

The three boards are disconnected for this release. No firmware was flashed and the tenant and XiaoZhi activation were preserved. Follow [the AI workflow](setup/LOCAL_ENVIRONMENT_AI_VI.md), [OTA runbook](../coreiot/ota/README.md), [technical report support](report/T09_T14_IMPLEMENTATION.md) and [evidence index](evidence/EVIDENCE_INDEX.md).

The dashboard dependency audit identified an affected transitive PostCSS version. The lockfile pins PostCSS 8.5.23, and the runtime dependency audit reported zero known findings after the change. [PostCSS advisory](https://github.com/advisories/GHSA-fxqj-rqcc-2cmp)

The QR image generator uses qrcode's pure-Python PNG backend. This removes the optional Pillow dependency while keeping PNG output and Python 3.10 support. [qrcode PNG backend](https://pypi.org/project/qrcode/8.2/)

## Deployment carried forward from V3.1.0

This software release retains the deployed firmware version. The three room connector numbers map to raw ESP32-S3 pins using the [OhStem board diagram](https://ohstem.vn/wp-content/uploads/2023/12/pinout-mach-yolo-uno.png). The actuator diagnostic and production room firmware share these constants. Firmware ACKs record firmware output confirmation. Physical rotation and illumination require operator observation.

CoreIOT sends current child state as a flat untimestamped record and preserves source timestamps on historical samples. MQTT PUBACKs show broker transport acceptance. Verify child entities, stored keys, alarms, and dashboard behavior separately in the tenant.

Use a [ThingsBoard Switch Control](https://thingsboard.io/iot-hub/widgets/switch-control/) per output. Select the corresponding child and use a two-way setter. Select the matching getter and read `result.success === true && result.on === true` if the widget version supports response conversion, or use the latest telemetry field to initialize state. Fan toggles use `getFan/setFan`, the living LED uses `getLed/setLed`, and bedroom RGB uses `getRgb/setRgb` with switch telemetry key `rgb_led_on`. Setter replies retain correlated command IDs. Getter replies expose both `state` and the normalized boolean `on`. Missing or stale state produces an error. The actual tenant widget needs an operator check. [Dashboard recipe](../coreiot/dashboards/README.md)

The dashboard stores credentials and conversation ID in browser session storage. Sign out clears the local credential. XiaoZhi supports the existing pinned desktop checkout with Manual Mic and Wake Word disabled. [Desktop setup](XIAOZHI_SETUP_VI.md)

Use `python scripts/package_submission.py --ref HEAD --output dist/submission/v3.1.1-rc.1` to create the source, documentation, results and report-support ZIP files. It verifies archive entries, extracted source and checksums. The report template still needs real team metadata, approved figures and the actual demo link.

## Demo evidence

| Segment | Criteria | Capture and filename |
|---|---|---|
| Show three boards and both fresh rooms | T06, T08, T10 | `01-wiring-and-telemetry.png`, caption “Yolo UNO room telemetry via the USB coordinator” |
| Demonstrate a confirmed local toggle and private coordinator web view | T07, T10, N06 | `02-local-control.png`, correlate firmware ACK with the observed actuator |
| Open both child tables, toggle once under supervision, show an alarm | T11, T12, T15 | `03-coreiot-dashboard.png`, `04-coreiot-alarm.png`, sanitize tenant dashboard template export |
| Use manual mic for “Bật quạt phòng khách”, “Nhiệt độ phòng ngủ bao nhiêu?” and “Turn off the living room fan” | N01, N02 | `05-voice-tool-result.png`, record mic input, tool result, observed output and speaker reply |
| Optional verified evidence | T09, T13, T14 | Actual anomaly publication, received alert and OTA recovery only when recorded |

Fill timestamps after recording the 5–10 minute video. Record team names, class code, group code, contribution percentages and the approved video URL in [the report draft](report/REPORT_DRAFT.md). Collect command service timing without new actuation using `python scripts/measure_hardware.py --since <UTC-start> --until <UTC-end> --output lab-evidence/command-timing.csv`. This timing excludes the browser, broker and microphone.

For T09 record independent normal training, normal test and anomaly test sessions with `scripts/collect_environment.py`. Use their actual UTC windows with `ai/training/fit_environment.py --normal-start ... --normal-end ... --test-normal ... ... --test-anomaly ... ... --metrics lab-evidence/model-holdout.json`. Fit only on hardware rows. Keep the holdout independent and capture dashboard plus CoreIOT publication before claiming T09.
