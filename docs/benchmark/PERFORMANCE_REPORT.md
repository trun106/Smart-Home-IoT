# Assistant performance report

## V3.1.0 offline regression

The immutable V2.2 acceptance set was rerun with identical simulator fixtures and no provider calls. Exact plan and intent were **20/22 (90.9%)**, fresh query answers **8/8**, ordered compounds **3/3**, and unintended actuation **0/22**. Slot precision, recall and F1 were **100%, 50%, 66.7%**. Simulator wall time was 0.157–2.516 ms, mean 0.912 ms, median 0.697 ms, P95 1.984 ms. These measurements exclude physical transport and voice. The per-case CSV and aggregate JSON are in [benchmark results](../../benchmarks/results/).

## V2.1 historical results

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

## V2.1 historical reproduction and live measurements

Run the same [benchmark harness](../../benchmarks/README.md) with `--mode offline`, `--mode cloud-only`, `--mode hybrid` or `--mode local-llm`. Use the fixed corpus for each mode under the same transport and test conditions. Actual Cloud LLM-only, live hybrid and local Ollama comparisons need an endpoint and model. No provider or local model was configured on the test machine. CoreIOT and hardware latency, audio timing and update duration require lab evidence. Use the [evidence protocol](../evidence/EVIDENCE_INDEX.md) for the 500 ms local ACK, 2 s model median, 3 s cloud-assisted ACK and 5 s complex end-to-end targets.

[Raw predictions and summaries](../../benchmarks/results)
## V2.2 targeted acceptance

Both runs used the current scorer and identical seeded sensor values on the same machine. V2.1 used `59cd8ff`; V2.2 used `b904df9`. The 22 acceptance fixtures were committed at `f4fb027` before implementation. Their LF SHA-256 is `6ca4b457343a9aad226d57b1a85e67c5f03d945f4580515172391e4e0a65f640`. They exercise the audit defects and were authored for the project. Broader accuracy needs an independently reviewed holdout.

| Metric | V2.1 simulator | V2.2 simulator |
|---|---:|---:|
| Correct observed intent outcome | 17/22 | 20/22 |
| Exact complete result | 9/22 | 20/22 |
| Correct room slots | 7/13 | 11/13 |
| Correct control device slots | 1/4 | 2/4 |
| Correct named sensor selectors | 8/11 | 11/11 |
| Correct fresh sensor answers | 6/8 | 8/8 |
| Freshness contract | 0/11 | 11/11 |
| Ordered acknowledged actions | 18/22 | 20/22 |
| Correct operation order | 1/3 | 3/3 |
| Successful eligible compounds completed | 0/2 | 2/2 |
| Requested clarification behavior | 8/8 | 8/8 |
| Invalid requests rejected | 4/4 | 4/4 |
| Cases with unintended dispatch | 1/22 | 0/22 |
| Exact successful execution among eligible cases | 0/10 | 8/10 |
| Fast Path | 8/22 | 11/22 |
| Model calls | 0 | 0 |
| Routing P95 | 1.64 ms | 2.46 ms |
| Simulator wall time P95 | 6.34 ms | 5.01 ms |

The historical 55/60 remains under the V2.1 scoring method above. The V2.2 freshness contract needs explicit sample timestamps for valid named reads and a matching unavailability response for stale data. V2.1 can still earn answer credit on the new set without supplying that metadata. The stale-then-control case dispatched a fan on V2.1. V2.2 reported unavailable data and skipped the dependent actuation. Two V2.2 offline cases safely asked for clarification, one courtesy-wrapped conditional and one English last-device phrasing. The required Vietnamese follow-up is covered by the MCP integration test.

Both measured modes were deterministic. Cloud-only endpoint configuration was missing at startup. Cloud-only, hybrid provider and optional local Ollama runs remain pending. See [provider setup](../setup/CLOUD_LLM.md) and the [benchmark commands](../../benchmarks/README.md) for equivalent runs. Provider latency, hardware ACK timing and paired voice timings require separate observations. [Predictions and summaries](../../benchmarks/results)
