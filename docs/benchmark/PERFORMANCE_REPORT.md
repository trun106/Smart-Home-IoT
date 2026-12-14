# Performance report

The 169-case regression corpus compares the original checkout at `ba738a6` to V2 in simulator mode. It was reused to diagnose and fix routing errors. The independent 41-case supplemental corpus uses broader paraphrases, conditionals, questions and refusals. The tests count a control plan as exact when the ordered room, device, action and applicable RGB parameters match. Query scoring checks the route and success, not sensor slots or the correctness of spoken text.

| Metric | Baseline, 169 | V2 offline, 169 | V2 supplemental, 41 |
|---|---:|---:|---:|
| Intent outcome accuracy | 78.7% | 100% | 53.7% |
| Exact action-plan accuracy | 76.3% | 100% | 53.7% |
| Slot F1 | 81.9% | 100% | 57.1% |
| Invalid rejection | 25.0% | 100% | 100% |
| Clarification on ambiguous set | 63.6% | 100% | 100% |
| Valid simulated execution | 90.5% | 100% | 32.1% |
| Assistant time mean | 2.89 ms | 3.24 ms | 2.18 ms |
| Assistant time P50 | 2.38 ms | 2.69 ms | 1.29 ms |
| Assistant time P95 | 7.63 ms | 7.80 ms | 7.60 ms |
| Assistant time P99 | 13.02 ms | 15.06 ms | 10.72 ms |
| LLM calls per request | 0 | 0 | 0 |

See [chart](../../benchmarks/results/comparison.svg) and [raw data](../../benchmarks/results). Times use a monotonic clock. The CSV contains latency and separate per-case initialization measurements. The elapsed value starts after orchestrator setup and ends after simulated dispatch. Initialization includes creating a per-case gateway and rebuilding its FAISS index. In-process values exclude HTTP, radio, physical actuation and cloud network latency.

Vocabulary caching and strict parsing improved the regression path and prevented previously misdirected requests in this corpus. The supplemental test exposes remaining limits on open-ended paraphrases, complex conditional control and speech-like phrasing without a model. The 95% accuracy and 99% execution targets do not generalize to that set. The paper's 21,048.98 ms average and 6.17 tokens/s describe prior local model inference.

Cloud-only, hybrid-with-live-model and local-Ollama runs require configured model endpoints. This repository includes mock provider failure/timeout and structured validation checks. No provider cost or real-world P95 values were measured. Radio loss, hardware ACK, cloud RPC, voice, sensor-to-UI, CPU/RSS under production load and OTA duration need the [capture procedure](../evidence/EVIDENCE_INDEX.md).
