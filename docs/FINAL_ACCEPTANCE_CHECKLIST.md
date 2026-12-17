# V3.1.1 submission checklist

## Completed in the workspace

- [x] Baseline audit and dedicated branch
- [x] Versioned ESP-NOW and serial protocol, registry and correlated firmware ACKs
- [x] Mock/hardware separation and fail-closed hardware control
- [x] MQTT Gateway protocol, RPC and bounded offline telemetry buffering
- [x] Session-aware assistant, bounded plan validation, and offline routes
- [x] MCP tool integration, local model pipeline, event storage and dashboards
- [x] Three Yolo UNO roles, diagnostic and OTA builds, backend regression tests, dashboard production build and TypeScript checks
- [x] Development, diagnostic and pre-implementation frozen evaluation splits with raw predictions and timings
- [x] Passive Windows USB discovery and simulator and hardware preflight modes
- [x] Yolo UNO OTA versions 3.0.0 and 3.0.1 built and manifest-checked
- [x] Report-ready chapters, grading table, test matrix and demo script

## Requires deployment evidence

- [x] Verify all three board identities and live channel-11 telemetry with encrypted peers. See the [physical evidence](evidence/FINAL_PROJECT_ACCEPTANCE.md).
- [x] Capture at least 100 passive real sensor observations per room.
- [ ] Capture PIR stimulus, ADC calibration, supervised fan/LED/all-four-pixel output, offline local control and command timing.
- [ ] Collect independent labeled T09 and TinyML training and holdout sessions. Verify real model deployment, inference and publication.
- [ ] Connect an authorized CoreIOT Gateway tenant, configure widgets, RuleChain and delivery, and export tenant files.
- [ ] Capture real OTA checksum/reboot/recovery, microphone-to-speaker, and representative real datasets.
- [ ] If live provider comparison is included in the report, run hybrid and cloud-only modes with the actual configured provider.
- [ ] Complete team IDs, contribution shares, screenshots and video timestamps.
- [ ] Update the lecturer's original template with the [report insertions](report/FINAL_REPORT_INSERTIONS.md) and the real demo link. Export `CC04_Smart_Home_IoT_Report_FINAL.docx` and `CC04_Smart_Home_IoT_Report_FINAL.pdf`.
