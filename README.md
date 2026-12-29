# local-llm-evals

Execution-graded coding and tool-use evals for local LLMs, with llama.cpp speed benchmarks on a 6 GB laptop GPU.

- **Coding:** 10 small tasks (Python, Bash, TypeScript, JavaScript). The model's code is run against tests in a sandbox.
- **Tool use:** 11 cases that check tool choice, arguments, staying in scope and ignoring a prompt injection. The tools are never executed.
- **Python standard library only.** No packages to install.

## Results

Laptop: RTX 3060 Laptop (6 GB, 80 W), i7-10870H, 64 GB DDR4-2933, Kali Linux, llama.cpp b13554 (CUDA).

| Model | Coding | Tool use | Median s per coding task | Tokens/s (`tg128`) |
|---|---|---|---|---|
| Qwen3.5-4B Q4_K_M | 20/30 | 30/33 | 3.0 | 78.7 |
| Qwen3.5-4B, thinking | 18/30 | 33/33 | 25.7 | 78.7 |
| Qwen3.5-9B Q4_K_M | 34/50 | 55/55 | 3.8 | 47.7 |
| Qwen3.5-9B, thinking | 35/50 | 55/55 | 49.6 | 47.7 |
| gpt-oss-20b MXFP4, low effort | 43/50 | 44/55 | 11.2 | 30.0 |
| gpt-oss-20b MXFP4, medium effort | 49/50 | 50/55 | 37.4 | 30.0 |

Speed is from `llama-bench`, measured once per model file. gpt-oss-20b ran with `--n-cpu-moe 14`; the others were fully on the GPU.
Raw data: [`results/`](results) and [`bench/raw/`](bench/raw).

## Run it

You need Linux, Python 3.10+, `bwrap` (bubblewrap), `prlimit`, Node.js 22.18+ (runs TypeScript directly) and a running `llama-server`. GPU telemetry uses `nvidia-smi`.

```bash
# check the sandbox and the graders first; no model needed
python3 -I sandbox.py
python3 -I harness.py --selftest

# start a model
llama-server -m gpt-oss-20b-MXFP4.gguf --host 127.0.0.1 --port 8080 \
  -np 1 -ngl 99 --n-cpu-moe 16 -fa on -c 8192 --jinja

# run both suites
python3 -I harness.py --suite all --profile gptoss-medium --repeat 5 --max-tokens 4096 --label medium
```

- `--n-cpu-moe 16` is the safer setting on 6 GB. The results above used 14, which is about 2 tokens/s faster but ran out of GPU memory in [one of two reruns](bench/raw/gpt-oss-20b-ncmoe-rerun-20261229.md).
- Sampling settings for each model are in `profiles.json`.
- The Qwen thinking runs used `llama-server --reasoning-budget 2048`.
- If your server needs an API key, set `LLAMA_API_KEY` or `LLAMA_API_KEY_FILE`.
- `thermal_baseline.py` runs a 5-minute sustained load. Use it before trusting any laptop benchmark.

## Limits

- **Few tasks.** Repeating one task five times is not five different tasks, so treat small gaps as noise. The same 4B setup scored 14/30 and 20/30 on two runs.
- **One laptop, one quantization per model,** and a home-made task set.
- **`multi_host_followup` is unfair to gpt-oss.** The grader looks at one turn and expects two tool calls. gpt-oss makes one call per turn, so it scored 0/5 at both efforts.
- **The sandbox stops accidents, not attackers.** Model-written code runs with no network and no access to your files, but this is not a hardened jail.

## Notes on the raw data

- **Folder timestamps are out of order on 21 December.** The laptop's clock reset when it was cleaned, so the `pre-cleaning` thermal run looks later than the `post-cleaning` ones. It was not.
- **The first 4B run** (`20261221-085104`, 14/30) was before cleaning, on a throttling laptop. Its speeds are not valid, and it is not in the table.
- **Two gpt-oss requests** (one per run) were flagged as thermally throttled, at 62 °C.
- **Failed benchmarks are kept.** `bench/raw/ncmoe-*.stderr` shows the out-of-memory errors. Local paths were shortened in those files.

## How it was made

I built this with an AI assistant, Claude Code, which wrote much of the harness and the tasks and ran most of the benchmarks.

MIT license.
