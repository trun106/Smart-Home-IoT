# CC04 Word report update package

Apply these insertions to the lecturer’s existing six-chapter Word file with its styles and tables. Keep the original university cover, headers and footers. The requested template was unavailable in the lab workspace. Capture identifiers and team metadata belong on the cover in the template’s existing fields.

## Chapter 1 · Objective and scope

Describe the system as two Yolo UNO ESP32-S3 room nodes and a coordinator on channel 11, connected to a Windows gateway over native USB CDC. List the priority portfolio from the [acceptance matrix](../evidence/FINAL_PROJECT_ACCEPTANCE.md). Keep experimental claims tied to recorded acceptance evidence.

## Chapter 2 · Architecture

Explain the separation between encrypted peer commands, gateway-confirmed state, persistent telemetry and cloud synchronization. The coordinator validates the room identity and routes the application acknowledgement. The gateway uses the acknowledgement to update command state. Physical response is independently observed during a supervised trial.

## Chapter 3 · Implementation and figures

| Anchor | Insert beneath the corresponding subsection | Caption or content |
|---|---|---|
| FIG03-A | Physical architecture | Three Yolo UNO roles and verified USB CDC assignments. Label Coordinator COM9, Living Room COM10, Bedroom COM11. Add the physical photograph. |
| FIG03-B | Embedded control | Authenticated maintenance UI and confirmed fan control on the coordinator AP with PC gateway stopped. Add actual UI screenshot. |
| FIG03-C | Local dashboard | Two rooms with recent DHT20/PIR readings and living-room ADC. Pair visible confirmed output state with observed loads. |
| FIG03-D | Environment detection | Trained per-room model with model version, fresh inference, anomaly score and threshold. Include separate creation and clearing events after training. |
| FIG03-E | Cloud integration | CoreIOT child-device telemetry and RPC result matching the local command record. |
| FIG03-F | RuleChain and notification | Active and cleared alarm with matching notification receipt, with authorized recipient details concealed. |
| FIG03-G | OTA | Coordinator 3.0.0, assigned 3.0.1, verified transfer and boot on 3.0.1, followed by both rooms returning online. Use frames from the approved recording. |
| FIG03-H | Voice assistant | Manual Mic, actual tool invocation and response from the pinned XiaoZhi installation. |
| FIG03-I | Event history | Persistent command, offline/reconnect, and alarm or anomaly transitions, including a history reload. |

The on-device classifier is distinct from the gateway anomaly detector. The ESP32-S3 classifier uses temperature and humidity with three binary32 coefficients. It reports a binary class and measured inference time in microseconds. The gateway environmental model fits a per-room center and scale from labeled normal observations, then applies a standardized distance and alert hysteresis. Add training confusion matrices and the on-device inference figure after physical deployment has been verified.

## Chapter 4 · Results

Insert the **Physical deployment** timing table from the [acceptance evidence](../evidence/FINAL_PROJECT_ACCEPTANCE.md). Insert [the physical sensor timing figure](../evidence/FINAL_SENSOR_INTERVALS.svg) at FIG04-A. Report that all expected sensor fields were present in 109 living-room and 110 bedroom observations and include the 327-second UTC interval. Freshness is a single observation for each room. Telemetry arrival intervals reflect the combined board, coordinator and gateway path. The read-only capture had no trial labels.

Insert the [five-corpus results](../benchmark/FINAL_PROJECT_RESULTS.md) under the assistant evaluation subsection. State the scoring denominator and identify these latency measurements as request handling with simulated transport. Report cloud-provider and physical transport performance only with their own trial boundaries.

Populate rows for application ACK, physical output, RPC, RuleChain, notification, reconnect, voice and OTA after their supervised trial records are available. Include denominator, successes, failures, minimum, maximum, mean, median and P95. The gateway ACK interval is a software/firmware confirmation boundary. Keep physical response and voice timings sourced from a synchronized recording.

## Chapters 5 and 6 · Conclusions and evidence

Use the current acceptance matrix to update the self-assessment. Append sanitized evidence with source commit, measurement window and actual video timestamps. Use the [Vietnamese recording guide](../demo/FINAL_DEMO_SCRIPT_VI.md) as a shot index, then replace estimates with timestamps from the finished edit. In Word, refresh the table of contents, caption numbering and page references. Save the final DOCX and export PDF after verifying the cover, headers, footers and table pagination.
