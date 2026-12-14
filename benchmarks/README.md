# Assistant and command benchmarks

The fixed bilingual corpus in `datasets/evaluation.jsonl` contains expected actions and outcomes. It is an authored simulation evaluation suite with template variation, so category accuracy reflects these prompts. A separate supplemental set contains 41 broader prompts. The 169 regression cases were used during routing fixes. The separate smoke examples in the root README exercise setup. Measured durations include local parsing, context and simulated dispatch after per-case initialization.

From the repository root with gateway Python dependencies installed:

```sh
python benchmarks/scripts/evaluate.py --mode offline --output benchmarks/results/offline.csv
git worktree add --detach ../smart-home-baseline ba738a6
python benchmarks/scripts/evaluate.py --mode baseline --gateway ../smart-home-baseline/gateway --output benchmarks/results/baseline.csv
python benchmarks/scripts/evaluate.py --mode offline --dataset benchmarks/datasets/supplemental.jsonl --output benchmarks/results/supplemental.csv
python benchmarks/scripts/chart.py benchmarks/results/baseline.json benchmarks/results/offline.json benchmarks/results/comparison.svg
```

With the same corpus and a configured provider, run `--mode hybrid` and `--mode cloud-only` using unique output names. Run Ollama as another provider using its OpenAI-compatible endpoint. Credentials and model IDs stay in the environment. The script emits per-command CSV and summary JSON. Hardware, CoreIOT and voice timing require the [evidence procedure](../docs/evidence/EVIDENCE_INDEX.md).

## V2.1 fixed evaluation

The 60-case `datasets/final_v21.jsonl` corpus was committed at `e5adf78` before implementation. `v21_final_v2.csv` uses the V2 checkout at `9aaca23`, while `v21_final_rc.csv` uses source candidate `3b72f30`. The CSV exports prompt, expected outcome/action slots, actual outcome/actions, dispatch attempts, trace timings and clarification.

```sh
git worktree add --detach ../smart-home-v2-base 9aaca23
python benchmarks/scripts/evaluate.py --gateway ../smart-home-v2-base/gateway --mode offline --dataset benchmarks/datasets/final_v21.jsonl --output benchmarks/results/v21_final_v2.csv
python benchmarks/scripts/evaluate.py --mode offline --dataset benchmarks/datasets/final_v21.jsonl --output benchmarks/results/v21_final_rc.csv
```

Use a configured provider with `--mode hybrid`, `--mode cloud-only`, or `--mode local-llm` and a new output filename. Provider configuration loads from the specified gateway's `.env` or the environment. Local-model mode requires a loopback endpoint. The final set remains fixed for this candidate.
