# 01: which model to run on an 8 GB RTX 3070 laptop

**Question.** What is the most capable model that runs fully or mostly on the GPU at 20 tokens/s or more, for chat, world-building and writing, with good long-context recall and reliable tool calling?

**Answer.** Qwen3.5-9B (Q4_K_M) is the daily model: it fits entirely in VRAM with a 32K context, generates at 55–65 tokens/s, recalled every hidden fact up to 30K tokens and passed every tool-calling task. Qwen3.6-35B-A3B is usable as a slower, larger option (about 28 tokens/s in chat) but reads prompts roughly 15 times slower.

Measured 2026-12-22 on: RTX 3070 Laptop GPU (8 GB), i7-12700H, 32 GB RAM, Ubuntu 23.10, NVIDIA driver 535.171.04, llama.cpp v1.2.0 (build b13368). The laptop was in normal use during the runs (browser open, other containers running, swap full), so CPU-dependent numbers are pessimistic and noisy.

## Results

### Speed (`llama-bench`, 512-token prompt, 128 generated tokens, flash attention on)

"Depth" is how many tokens were already in the context before the test.

| Model | KV cache | Depth | Generation (tokens/s) | Prompt reading (tokens/s) | Peak VRAM |
| --- | --- | --- | --- | --- | --- |
| Qwen3.5-9B Q4_K_M (5.7 GB), all on GPU | f16 | 0 | 65.2 | 2,244 | 6.8 GB |
| | f16 | 8K | 62.1 | 2,049 | |
| | f16 | 16K | 59.3 | 1,843 | |
| | f16 | 32K | 54.7 | 1,543 | |
| | q8_0 | 0 | 62.7 | 2,146 | 6.3 GB |
| | q8_0 | 32K | 39.6 | 1,268 | |
| Gemma 4 E4B abliterated Q4_K_M (5.3 GB), all on GPU | f16 | 0 | 83.7 | 5,107 | 4.0 GB |
| | f16 | 8K | 79.0 | 4,123 | |
| | f16 | 16K | 75.3 | 3,546 | |
| Qwen3.6-35B-A3B UD-IQ4_XS (17.7 GB), `--n-cpu-moe 28` | f16 | 0 | 20.7 | 116 | 7.3 GB |
| | q8_0 | 0 | 13.5 | 113 | 7.7 GB |
| | q8_0 | 16K | 15.3 | 107 | |
| | q8_0 | 32K | 21.5 | 104 | |

Peak VRAM is for the whole run of that row group, including the deepest context tested.

For Qwen3.5-9B the full-precision (f16) KV cache is the better choice: it fits at 32K and is faster than the 8-bit cache, which only saves 0.5 GB.

The 35B model's `llama-bench` generation figures vary between 13 and 22 tokens/s with no pattern by depth; other jobs were using the CPU during those runs. Through `llama-server` in the tool-calling and recall tests it generated at 26–33 tokens/s (median 28, six replies of 40+ tokens) and read prompts at about 96 tokens/s.

### How many expert layers to keep in RAM (35B model, depth 0, f16 KV)

The model has 40 layers. `--n-cpu-moe N` keeps the expert weights of the first N layers in system RAM and everything else on the GPU.

| `--n-cpu-moe` | Generation (tokens/s) | Prompt (tokens/s) | Peak VRAM | Outcome |
| --- | --- | --- | --- | --- |
| 24 | | | | fails to load (needs 8.5 GB of VRAM) |
| 26 | | | 8.0 GB | loads, then runs out of VRAM |
| 28 | 20.7 | 116 | 7.3 GB | best that fits |
| 30 | 19.4 | 111 | 6.6 GB | |
| 34 | 17.1 | 100 | 5.2 GB | |
| 40 | 14.3 | 88 | 2.9 GB | all experts in RAM |

The process uses 17.2 GB of system RAM in every case. Thread count (6, 8 or 12) made no clear difference.

### Long-context recall (`needle.py`)

Five facts hidden at 10%, 30%, 50%, 70% and 90% of a synthetic lore document, each asked for separately. Thinking off.

| Model | Document size (tokens) | Recalled |
| --- | --- | --- |
| Qwen3.5-9B | 8.2K / 16.2K / 30.3K | 5/5, 5/5, 5/5 |
| Qwen3.5-9B abliterated | 8.2K / 16.2K / 30.3K | 5/5, 5/5, 5/5 |
| Gemma 4 E4B abliterated | 8.2K / 14.2K | 5/5, 5/5 |
| Qwen3.6-35B-A3B | 8.2K | 5/5 |

Reading the 30K document for the first question took Qwen3.5-9B 34 seconds. The 35B model was not tested beyond 8K because a cold 30K prompt takes it about five minutes.

### Tool calling (`toolcall.py`)

Six mock tools (notes list/read/write/search, web search, web fetch) and five tasks needing 1 to 5 calls.

| Model | Thinking | Tasks passed | Invalid calls |
| --- | --- | --- | --- |
| Qwen3.5-9B | off | 15/15 | 0 |
| Qwen3.5-9B | on | 15/15 | 0 |
| Qwen3.5-9B abliterated | off | 15/15 | 0 |
| Qwen3.5-9B abliterated | on | 15/15 | 0 |
| Gemma 4 E4B abliterated | off | 15/15 | 0 |
| Qwen3.6-35B-A3B | off | 5/5 (one run per task) | 0 |

With thinking on, the client must send the model's `reasoning_content` back with each assistant turn. Without it, Qwen3.5-9B made the right tool calls but its final answer arrived in `reasoning_content` with empty `content` (3 of 3 runs on one task).

## What did not match the published numbers

- Articles report about 32 tokens/s generation and 340 tokens/s prompt reading for the 35B model on the same GPU. Here chat generation reached about 28 tokens/s, but prompt reading stayed near 100 tokens/s. The cause was not isolated; the busy machine and full swap are the likely factors.
- The official llama.cpp Linux CUDA binaries (built for CUDA 12.8) do not run on NVIDIA driver 535: the model loads and the first kernel launch fails with `CUDA error: device kernel image is invalid`. The fix used here is a source build against CUDA 12.2 (below).

## Not done

- Qwen4-35B-A3B (released December 2026) and the `--moe-cache-mib` expert cache were not tried.
- The abliterated Qwen3.6-35B-A3B build was not downloaded.
- No measurement of writing quality; the ranking between models on quality rests on published benchmarks, not on anything here.

## Follow-up: abliterated Qwen3.5-9B as the default

The chat stack's default preset now uses `llmfan46/Qwen3.5-9B-Ultra-Uncensored-Heretic-GGUF` (Q4_K_M, 5.53 GB), an abliterated build of the same model. It matched the original on recall and tool calling (tables above) and generated at 64 tokens/s through `llama-server` on a cool GPU (two 350-token replies). `llama-bench` was not run on it. Its refusal rate was not measured; the card's figure is 4 refusals per 100 prompts against 86 for the original.

## Reproducing

Models (place in `models/` at the repo root; checksums verified against Hugging Face):

- `unsloth/Qwen3.5-9B-GGUF` → `Qwen3.5-9B-Q4_K_M.gguf`
- `llmfan46/Qwen3.5-9B-Ultra-Uncensored-Heretic-GGUF` → `Qwen3.5-9B-Ultra-Uncensored-Heretic-Q4_K_M.gguf`
- `unsloth/Qwen3.6-35B-A3B-GGUF` → `Qwen3.6-35B-A3B-UD-IQ4_XS.gguf`
- `llmfan46/gemma-4-E4B-it-ultra-uncensored-heretic-GGUF` → `gemma-4-E4B-it-ultra-uncensored-heretic-Q4_K_M.gguf`

llama.cpp build for driver 535 (no sudo, nothing installed on the host): unpack the `b13368` source tarball into `tools/llama.cpp/b13368-cuda12.2/src`, then inside the `nvidia/cuda:12.2.2-devel-ubuntu22.04` image run

```bash
apt-get update && apt-get install -y cmake git libssl-dev ca-certificates
cmake -S src -B build -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=86 \
      -DCMAKE_EXE_LINKER_FLAGS="-Wl,--allow-shlib-undefined" -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF
cmake --build build -j 16 --target llama-server llama-bench llama-cli
```

and copy `build/bin` to `out/bin`, plus `libcudart.so.12`, `libcublas.so.12`, `libcublasLt.so.12` and `libnccl.so.2` from the image to `out/lib`. The linker flag is needed because the driver library `libcuda.so.1` is absent in the container. `env.sh` points the scripts at `out/`.

Then:

```bash
./bench.sh qwen3.5-9b-q4km Qwen3.5-9B-Q4_K_M.gguf                      # speed
./bench.sh qwen3.6-35b Qwen3.6-35B-A3B-UD-IQ4_XS.gguf -ncmoe 28          # extra llama-bench flags pass through
../../stack/run-server.sh fast &                                         # then, against the server:
python3 needle.py --label qwen3.5-9b --sizes 8000,16000,30000
python3 toolcall.py --label qwen3.5-9b --thinking on --runs 3
```

Raw outputs are in `results/` (`*.jsonl` per test, `*.mem` for peak memory).
