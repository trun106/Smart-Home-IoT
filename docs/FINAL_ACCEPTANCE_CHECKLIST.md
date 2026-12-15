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

- [ ] Reconnect and identify the existing three-board deployment. Run the [lab workflow](LAB_VERIFICATION_GUIDE_VI.md) without reflashing the working system.
- [ ] Capture sensor validity, PIR warmup, raw ADC calibration, supervised fan/LED/all-four-pixel output, offline local, timing and packet-loss trials.
- [ ] Connect an authorized CoreIOT Gateway tenant, configure widgets, RuleChain and delivery, and export tenant files.
- [ ] Capture real OTA checksum/reboot/recovery, microphone-to-speaker, and representative real datasets.
- [ ] If live provider comparison is included in the report, run hybrid and cloud-only modes with the actual configured provider.
- [ ] Complete team IDs, contribution shares, screenshots and video timestamps.
- [ ] Export the Word template with actual course identifiers to `[ClassCode]_[GroupCode]_IoTReport.pdf` and add the demo link.
