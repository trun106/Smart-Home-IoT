# Assistant and command benchmarks

The fixed bilingual corpus in `datasets/evaluation.jsonl` contains expected actions and outcomes. It is an authored simulation evaluation suite with template variation, so category accuracy reflects these prompts. A separate supplemental set contains 41 broader prompts. The 169 regression cases were used during routing fixes. The separate smoke examples in the root README exercise setup. Measured durations include local parsing, context and simulated dispatch after per-case initialization.

From the repository root with gateway Python dependencies installed:

```sh
python benchmarks/scripts/evaluate.py --mode offline --output lab-evidence/offline.csv
git worktree add --detach ../smart-home-baseline ba738a6
python benchmarks/scripts/evaluate.py --mode baseline --gateway ../smart-home-baseline/gateway --output lab-evidence/baseline.csv
python benchmarks/scripts/evaluate.py --mode offline --dataset benchmarks/datasets/supplemental.jsonl --output lab-evidence/supplemental.csv
python benchmarks/scripts/chart.py lab-evidence/baseline.json lab-evidence/offline.json lab-evidence/comparison.svg
```

With the same corpus and a configured provider, run `--mode hybrid` and `--mode cloud-only` using unique output names. Run Ollama as another provider using its OpenAI-compatible endpoint. Credentials and model IDs stay in the environment. The script emits per-command CSV and summary JSON. Hardware, CoreIOT and voice timing require the [evidence procedure](../docs/evidence/EVIDENCE_INDEX.md).

## V2.1 fixed evaluation

The 60-case `datasets/final_v21.jsonl` corpus was committed at `e5adf78` before implementation. `v21_final_v2.csv` uses the V2 checkout at `9aaca23`, while `v21_final_rc.csv` uses source candidate `3b72f30`. The CSV exports prompt, expected outcome/action slots, actual outcome/actions, dispatch attempts, trace timings and clarification.

```sh
git worktree add --detach ../smart-home-v2-base 9aaca23
python benchmarks/scripts/evaluate.py --gateway ../smart-home-v2-base/gateway --mode offline --dataset benchmarks/datasets/final_v21.jsonl --output lab-evidence/v21_final_v2.csv
python benchmarks/scripts/evaluate.py --mode offline --dataset benchmarks/datasets/final_v21.jsonl --output lab-evidence/v21_final_rc.csv
```

Use a configured provider with `--mode hybrid`, `--mode cloud-only`, or `--mode local-llm` and a new output filename. Provider configuration loads from the specified gateway's `.env` or the environment. Local-model mode requires a loopback endpoint. The final set remains fixed for this candidate.
## V2.2 acceptance and provider comparisons

The 22-case `datasets/v22_acceptance.jsonl` was committed before the V2.2 changes at `f4fb027`. These cases are project-authored acceptance fixtures. Use a held-out set reviewed by a person outside the implementation for future optimization or claims about broader language coverage.

Run the same V2.2 evaluator and corpus against both checkouts. All modes seed the same test-room readings, clear session state between cases, reproduce the case-specific setup and age selected readings. No USB devices are used.

```powershell
git worktree add --detach ../smart-home-v21 59cd8ff
python benchmarks/scripts/evaluate.py --gateway ../smart-home-v21/gateway --mode offline --dataset benchmarks/datasets/v22_acceptance.jsonl --output lab-evidence/v22-baseline.csv
python benchmarks/scripts/evaluate.py --mode offline --dataset benchmarks/datasets/v22_acceptance.jsonl --output lab-evidence/v22-offline.csv
python benchmarks/scripts/evaluate.py --mode cloud-only --dataset benchmarks/datasets/v22_acceptance.jsonl --output lab-evidence/v22-cloud.csv
python benchmarks/scripts/evaluate.py --mode hybrid --dataset benchmarks/datasets/v22_acceptance.jsonl --output lab-evidence/v22-hybrid.csv
# Point LLM_BASE_URL and LLM_MODEL at the configured Ollama server before the optional run.
python benchmarks/scripts/evaluate.py --mode local-llm --dataset benchmarks/datasets/v22_acceptance.jsonl --output lab-evidence/v22-ollama.csv
```

Cloud-only disables deterministic execution for grounded requests and uses the same safety gates. Unsupported, ambiguous and negated inputs may be rejected before a model call. Hybrid exercises the model only when the Fast Path requires assistance. `intent_accuracy` measures observed outcome labels. Room, device and sensor slots, actual values, telemetry freshness, and exact ordered actions are separate metrics with explicit denominators. Freshness credit requires explicit freshness and timestamps or the expected unavailable-room status, so legacy read responses without freshness metadata can earn value credit while missing freshness credit. Compound credit requires all conjuncts, in order. Unlabeled queries in legacy corpora are excluded from exact and valid-execution totals in the current evaluator. Each dispatch is counted for false actuation, including a dispatch that times out. Configure the [actual endpoint](../docs/setup/CLOUD_LLM.md) before recording a model result. Use a new CSV filename each time, including for older corpora.
