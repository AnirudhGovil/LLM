# LLM

Monorepo for my local experiments: running models on a laptop and seeing what fits.

## Hardware

| Part | Spec |
| --- | --- |
| GPU | NVIDIA GeForce RTX 3070 Laptop, 8 GB VRAM |
| RAM | 32 GB |
| SSD | 1 TB NVMe |

Everything here is meant to run within those limits: quantised weights, CPU/RAM offload and disk offload where the model doesn't fit in VRAM.

## Layout

```
experiments/
  <name>/        one folder per experiment
    README.md    what was tried, how to run it, what happened (VRAM, RAM, tokens/s)
    ...          code, configs, its own environment
```

Each experiment is self-contained, with its own dependencies. Anything shared by several experiments moves up to a top-level folder when it's needed.

## What is here

- `stack/`: the chat setup. Open WebUI, SearXNG for web search and `llama-server` presets. Start there to use a model.
- `experiments/01-model-bakeoff/`: which model to run on this laptop, with speed, recall and tool-calling measurements. Result: Qwen3.5-9B fully on the GPU at 55–65 tokens/s; the chat stack's default is an abliterated build of it.

## What stays out of git

Model weights, downloaded runtimes (`tools/`), datasets, outputs, caches, virtual environments and secrets are ignored (see `.gitignore`). Keep them in an ignored folder inside the experiment (`models/`, `data/`, `outputs/`) or outside the repo.
