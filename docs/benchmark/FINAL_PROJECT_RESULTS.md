# Final project offline assistant evaluation

The five frozen corpora ran using the offline assistant with simulated device transport. The dataset hashes and per-request predictions appear in the CSV and JSON files under `benchmarks/results/final-*`. End-to-end request latency starts after initialization and optional context setup. It includes local plan validation and simulated command execution.

| Corpus | Requests | Exact plans on scorable subset | Intent accuracy | Slot F1 | Unintended dispatch | Median / P95 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Evaluation | 169 | 139/139 | 100% | 100% | 0 | 0.656 / 1.123 |
| Supplemental | 41 | 35/35 | 100% | 100% | 0 | 0.697 / 1.213 |
| Frozen V2.1 | 60 | 54/54 | 100% | 100% | 0 | 0.745 / 1.201 |
| V2.2 acceptance | 22 | 22/22 | 100% | 100% | 0 | 0.337 / 1.216 |
| V3.1.1 regression | 12 | 12/12 | 100% | 100% | 0 | 0.452 / 1.657 |

The Frozen V2.1 exact-plan score improved from 49/54 to 54/54 across polite Vietnamese requests, contextual singular references, a one-character deletion in a room alias, Vietnamese RGB brightness, and device references scoped to the room in a condition. The evaluator preserved its original sensor fixture and kept dispatch subject to condition evaluation. All scored cases made zero LLM requests. The measured times describe this offline software run.

A live two-room query also exposed a gap in comparative phrasing. The assistant now maps “Phòng nào đang nóng hơn?” and the equivalent English questions to its existing warmest-room query. The regression checks that the result requires both room readings and issues no command.
