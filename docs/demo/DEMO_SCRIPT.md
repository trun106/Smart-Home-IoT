# Eight-minute live demo script

Only record a claim after its expected evidence appears. Keep the simulator and its records identified clearly if used as a fallback.

| Time | Action | Expected evidence |
|---|---|---|
| 0:00–0:45 | Show the Yolo UNO coordinator and both Yolo UNO room nodes, sensors, output driver, PC and private network. Explain F01/F02. | Board IDs and architecture, T06/T08 |
| 0:45–1:30 | Run `python scripts/start_gateway.py hardware --serial-port $Coordinator` from the repository root after the lab preflight. Open the dashboard at localhost:3000. Show physically triggered PIR and live DHT20. | E01, fresh telemetry and sequences |
| 1:30–2:15 | Toggle the living-room fan on and off from the PC. Join the embedded AP and toggle its LED. Compare ACK IDs, output and state in browsers. Show all four bedroom pixels. | E02/E03/E04, T07/T10 |
| 2:15–3:15 | Open the CoreIOT dashboard and call `setFan(true)` for `node_living_room`, then `setFan(false)`. Show child attributes/telemetry. Power-cycle the bedroom node and show disconnect and return. | E02/E05, T08/T11/T15 |
| 3:15–4:00 | Trigger a documented safe temperature or humidity trial and show the CoreIOT RuleChain and delivered email. | E06, T12/T13 |
| 4:00–5:00 | Say “Tắt quạt phòng khách”, then “Set the bedroom RGB to blue at sixty percent.” Show ACKs. Use one model-resolved compound command with the active provider. | E07/E08, N01/N02 |
| 5:00–5:45 | Show captured training data summary, local anomaly result and event history. | E09/E11, T09/N06 and TinyML when verified |
| 5:45–6:30 | Disconnect the WAN. Confirm local fan control or LED over the embedded AP. Restore network and show state synchronization. | E12 |
| 6:30–7:20 | If verified, assign the OTA package and show version `3.0.0` before assignment and `3.0.1` after reboot. Use a recorded time excerpt if transfer exceeds this segment. | E10, T14 |
| 7:20–8:00 | Present the measured metrics, disclose test scope, show the grading table and commit. | E13, report evidence |

Run `npm ci` and `npm run dev` from `web-dashboard` before filming. Run the [lab preflight](../LAB_VERIFICATION_GUIDE_VI.md) before recording. Enter the operator token off camera. Use the [CoreIOT guide](../../coreiot/README.md) for widget setup and the [voice matrix](../setup/XIAOZHI.md) for pairing.

## V3.1.1 additions

Before recording, check both rooms' live readings and demonstrate an observed load with its ACK. In **Environmental AI**, show model identity, a fresh score and the trigger line. If a physical model was trained, show its actual held-out results and a corresponding alarm create/clear in CoreIOT. When using the synthetic fixture, label the segment as a simulator demonstration.

For the OTA segment, follow [the supervised Vietnamese runbook](../../coreiot/ota/README.md). Show baseline version and boot ID, candidate manifest, authenticated update start, abort or success evidence, the new version, fresh packets from both rooms and actual load control. Use elapsed recording time across reboot. Insert measured timestamps after the recording. Capture failures on spare hardware only with authorization.
