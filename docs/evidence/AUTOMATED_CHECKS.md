# Automated checks

Checked on Windows on 14 December 2026. The checks below support software behavior and compilation.

| Check | Result | Reproduction |
|---|---|---|
| Original gateway | 8 passed at ba738a6 | `python -m pytest -q` from the baseline gateway |
| V2 gateway | 15 passed, including real stdio MCP initialization/tool discovery and simulator/API tool calls | `python -m pytest -q` from gateway |
| Simulator launcher | Actual HTTP requests returned 200 for health and both room states | `python scripts/start_gateway.py simulator`, then request `/health` and `/api/rooms` locally |
| Serial and MQTT protocol | Fake USB and MQTT checks in the V2 count | `python -m pytest -q tests/test_v2.py` |
| Dashboard | Production build and standalone TypeScript check passed | `npm ci`, `npm run build`, `npm exec -- tsc --noEmit --incremental false` from web-dashboard |
| Rule conditions | Temperature/humidity, occupied case and offline guard predicates passed | Execute the functions in `coreiot/rulechains/filters.js` in Node |
| Firmwares | Yolo UNO coordinator, living room and bedroom PlatformIO builds | `pio run -d firmware` |
| Benchmarks | 169 regression cases on original and V2 checkouts, 41 supplemental V2 cases | [CSV, JSON and chart](../../benchmarks/results) |

The gateway suite emitted one third-party OpenTelemetry deprecation warning. See the [evidence index](EVIDENCE_INDEX.md) for deployment checks requiring devices or accounts. The build environment used PlatformIO Core 6.1.19, the pinned ESP32 platform and Node v24.15.0.
