# Optional cloud planner

Create `gateway/.env` from `gateway/.env.example` and configure a low-latency text model on an OpenAI-compatible Chat Completions service. Start with a small model available in your tenant near the gateway. For example, set the following variables for an OpenAI project with access to GPT-4.1 mini, then enter the key in the private file.

```dotenv
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4.1-mini
LLM_API_KEY=
LLM_TIMEOUT_SECONDS=2.5
LLM_OUTPUT_MODE=json
LLM_JSON_MODE=true
```

Use the HTTPS API root including the provider's version path. The app appends `chat/completions`. `LLM_TIMEOUT_SECONDS` caps the whole request at 0.5–5 seconds, and the connection budget is 0.5 seconds. `LLM_OUTPUT_MODE=json` uses response format `json_object` when `LLM_JSON_MODE=true`. Set that flag false for a compatible text-only service and validate the returned JSON locally. `LLM_OUTPUT_MODE=tool` forces the declarative function `propose_home_plan`. Test both modes against the exact deployed endpoint and model. [OpenAI JSON and structured output](https://developers.openai.com/api/docs/guides/structured-outputs) · [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling)

The provider receives the request and grounded operation slots over TLS. Keep the key server-side in `gateway/.env` or the service environment. Restrict file access and avoid sending secrets or private data in prompts. The app validates the complete ordered plan locally and the model cannot directly operate devices. Explicit Fast Path commands work offline. Requests that require a model clarify on timeout or invalid output.

## Validate the exact provider

From the repo root, run the same labeled simulator cases first with a JSON override, then a tool override. These runs use controlled simulator state. Use fresh output filenames for later repetitions.

```powershell
$env:LLM_OUTPUT_MODE = 'json'
python benchmarks/scripts/evaluate.py --mode cloud-only --dataset benchmarks/datasets/v22_acceptance.jsonl --output lab-evidence/cloud-json.csv
$env:LLM_OUTPUT_MODE = 'tool'
python benchmarks/scripts/evaluate.py --mode cloud-only --dataset benchmarks/datasets/v22_acceptance.jsonl --output lab-evidence/cloud-tool.csv
Remove-Item Env:LLM_OUTPUT_MODE
```

Require at least one exact acknowledged plan and one correct named sensor query per mode, and examine all failures before enabling the chosen mode. Capture `stage_latency_ms.llm`, `elapsed_ms` and call count from each summary. During hardware trials correlate `timings_ms.hardware_ack_wait` and `serial_write` with the command ID. Use **LLM01** to record compatibility and **LLM02** for the baseline/hybrid comparison. The mock transports verify both request formats. Live endpoint credentials were unavailable for this release.

Loopback HTTP is available for optional Ollama at `http://127.0.0.1:11434/v1`. Its model must already be installed. Cloud deployment and normal offline controls work without Ollama. [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)
