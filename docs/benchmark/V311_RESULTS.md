# V3.1.1 measured results

The language evaluator ran with no Cloud LLM calls and a simulator transport. Exact scores use only cases with an exact-plan expectation. Intent includes every case. Durations use the evaluator's wall-clock interval around the request, excluding per-case initialization. The Windows V3.1.1 runs shared the computer with other build and validation processes. The recorded runs do not isolate a latency change between releases.

| Corpus | Cases | Exact plan | Intent | Slot F1 | False actuation | Elapsed mean / p95 |
|---|---:|---:|---:|---:|---:|---:|
| Frozen 22 · V3.1.0 | 22 | 20/22 | 20/22 | 66.67% | 0 | 0.912 / 1.984 ms |
| Frozen 22 · V3.1.1 | 22 | 22/22 | 22/22 | 100% | 0 | 2.630 / 6.568 ms |
| Development | 169 | 139/139 | 169/169 | 100% | 0 | 6.174 / 17.773 ms |
| Diagnostic | 41 | 35/35 | 41/41 | 100% | 0 | 3.868 / 9.499 ms |
| Frozen 60 | 60 | 49/54 | 55/60 | 94.77% | 0 | 3.740 / 7.351 ms |
| Independent paraphrases and adverse examples | 12 | 12/12 | 12/12 | 100% | 0 | 3.092 / 7.760 ms |

Frozen 22 slot precision stayed at 100%. Slot recall increased from 50% to 100%. The two repaired requests are v22-12 (grounded condition with courtesy and purpose) and v22-13 (off targeting the recent confirmed device in the same session). The frozen 60 still misses v21-009, v21-017, v21-037, v21-041 and v21-044. See raw prompts, predictions and dispatch counts in the [benchmark files](../../benchmarks/results/).

The [synthetic environmental fixture](../../benchmarks/results/v311_environment_synthetic/) has 60 training samples and 36 held-out samples per room. Both decision rules measured TP 15, TN 17, FP 1 and FN 3 per room. The inference timing includes standardized distance and both decision rules. It excludes radio, SQLite, HTTP and MQTT. The CSV records the score, label, classification and timing per point. Live hardware, tenant receipt and voice latency need their own measurements.
