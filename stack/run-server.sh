#!/usr/bin/env bash
# Start llama-server with one of the tested model presets, on 127.0.0.1:8080.
# Open WebUI (docker compose in this folder) talks to it at http://127.0.0.1:8080/v1.
#
#   ./run-server.sh fast     Qwen3.5-9B, abliterated (Heretic) build, fully in VRAM (default)
#   ./run-server.sh stock    Qwen3.5-9B as released by Qwen, for comparison
#   ./run-server.sh big      Qwen3.6-35B-A3B, expert weights in system RAM
#   ./run-server.sh wild     Gemma 4 E4B, abliterated (low-refusal track)
#
# Extra arguments are passed through to llama-server, e.g. ./run-server.sh fast -c 16384
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
source "$here/../experiments/01-model-bakeoff/env.sh"

preset="${1:-fast}"; [[ $# -gt 0 ]] && shift
case "$preset" in
  fast) model=Qwen3.5-9B-Ultra-Uncensored-Heretic-Q4_K_M.gguf
        args=(-c 32768) ;;
  stock) model=Qwen3.5-9B-Q4_K_M.gguf
        args=(-c 32768) ;;
  big)  model=Qwen3.6-35B-A3B-UD-IQ4_XS.gguf
        args=(-c 32768 --n-cpu-moe 28 -ctk q8_0 -ctv q8_0) ;;
  wild) model=gemma-4-E4B-it-ultra-uncensored-heretic-Q4_K_M.gguf
        args=(-c 32768) ;;
  *) echo "unknown preset: $preset (use fast, stock, big or wild)" >&2; exit 2 ;;
esac

exec "$LLAMA_BIN/llama-server" -m "$MODELS/$model" --alias "$preset" \
  --host 127.0.0.1 --port 8080 -ngl 99 -fa on -np 1 --fit off "${args[@]}" "$@"
