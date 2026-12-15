# V2.1 performance report

The final corpus contains 60 separately authored, labeled prompts. It was committed at `e5adf78` before implementation. Its LF-form SHA-256 is `c2f8393c6783f921e8def911fd7004495746901a8928cb976024d83f102a320d`. Candidate source `3b72f30` was committed before scoring. Review used the 169 development and 41 diagnostic cases. The final prompts were authored for this project and have no independent human or speech annotation.

## Frozen corpus comparison

Both versions ran on the same Windows machine in simulator mode with identical corpus, initial room state, session setup and scoring. Exact plans compare the ordered acknowledged room, device, action and applicable RGB slots plus expected request outcome. Query scoring measures outcome and absence of unintended actuation. Sensor-entity accuracy needs a separate labeled metric.

| Metric | V2 `9aaca23` | V2.1 `3b72f30` |
|---|---:|---:|
| Exact plan | 13/60 (21.7%) | 55/60 (91.7%) |
| Intent outcome | 21.7% | 91.7% |
| Valid requests executed as expected | 2/49 (4.1%) | 44/49 (89.8%) |
| Slot precision / recall / F1 | 100% / 5.3% / 10.0% | 100% / 90.1% / 94.8% |
| Clarification for ambiguous inputs | 3/3 | 3/3 |
| Invalid rejection | 8/8 | 8/8 |
| False actuation on final set | 0/60 | 0/60 |
| Fast Path | V2 trace unavailable | 44/60 (73.3%) |
| Model calls | 0 | 0 |
| Total latency mean | 1.12 ms | 1.90 ms |
| Total latency median | 0.84 ms | 1.96 ms |
| Total latency P95 | 1.87 ms | 3.97 ms |

### V2.1 fixed-set category scores

| Category | Exact |
|---|---:|
| English, unaccented Vietnamese, compound | 5/5 each |
| Vietnamese, typos | 4/5 each |
| Query | 6/6 |
| Group | 4/4 |
| Context, conditional, RGB | 3/4 each |
| Scenes | 2/2 |
| Ambiguous controls | 3/3 |
| Invalid requests | 8/8 |

The five misses were safe rejections. They covered a Vietnamese volitional wrapper, a short typo, a Vietnamese pronoun follow-up, a brightness expression and a possessive device reference in a condition. The 90% exact-plan and 93% slot-F1 targets were met on this corpus. The 95% intent target was missed. See [error analysis](../AI_ERROR_ANALYSIS.md).

### V2.1 phase timing on the frozen simulator set

| Phase | Samples | Median | P95 |
|---|---:|---:|---:|
| Routing and local parse | 60 | 0.61 ms | 1.26 ms |
| Context retrieval on measured paths | 3 | 0.67 ms | 0.71 ms |
| Validation | 44 | 0.09 ms | 0.15 ms |
| Simulated command dispatch | 36 | 0.04 ms | 0.11 ms |
| Hardware ACK wait | 0 | Pending physical board | Pending physical board |
| Actual model requests | 0 | Pending provider | Pending provider |

The overall time starts after per-case construction and context setup. Phase durations are monotonic spans and can overlap during independent control. V2.1 spends more time per command while completing substantially more of the requested actions. The 100 ms local parsing target is met in simulation.

## Development and diagnostic comparison

| Dataset | Cases | Earlier V2 exact | V2.1 exact |
|---|---:|---:|---:|
| Development regression | 169 | 100% | 100% |
| Diagnostic paraphrases | 41 | 53.7% | 100% |

The historical 76.3% is the earlier `ba738a6` deterministic pipeline on 169 cases. The historical TinyRAG figure around 21,049 ms measures model inference in another system.

## Reproduction and live measurements

Run the same [benchmark harness](../../benchmarks/README.md) with `--mode offline`, `--mode cloud-only`, `--mode hybrid` or `--mode local-llm`. Use the fixed corpus for each mode under the same transport and test conditions. Actual Cloud LLM-only, live hybrid and local Ollama comparisons need an endpoint and model. No provider or local model was configured on the test machine. CoreIOT and hardware latency, audio timing and update duration require lab evidence. Use the [evidence protocol](../evidence/EVIDENCE_INDEX.md) for the 500 ms local ACK, 2 s model median, 3 s cloud-assisted ACK and 5 s complex end-to-end targets.

[Raw predictions and summaries](../../benchmarks/results)
