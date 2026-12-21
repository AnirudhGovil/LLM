#!/usr/bin/env bash
# Speed benchmark for one model with llama-bench.
#   ./bench.sh <label> <model.gguf> [extra llama-bench args, e.g. -ncmoe 28]
# Environment: DEPTHS (context already filled before the test, default 0,8192,16384,32768),
#              KVS (KV-cache types, default "f16 q8_0"), REPS (default 3).
# Writes results/<label>.<kv>.jsonl (one line per test) and results/<label>.<kv>.mem
# (peak VRAM in MiB from nvidia-smi, peak process RAM in MiB).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; source "$here/env.sh"
label="$1"; model="$2"; shift 2
[[ -f "$model" ]] || model="$MODELS/$model"
mkdir -p "$here/results"
for kv in ${KVS:-f16 q8_0}; do
  out="$here/results/$label.$kv"
  ( peak=0; while :; do u=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits); (( u > peak )) && { peak=$u; echo "$peak" > "$out.vram"; }; sleep 1; done ) &
  sampler=$!
  status=0
  /usr/bin/time -f '%M' -o "$out.rss" "$LLAMA_BIN/llama-bench" -m "$model" -ngl 99 -fa on \
      -ctk "$kv" -ctv "$kv" -d "${DEPTHS:-0,8192,16384,32768}" -p 512 -n 128 -r "${REPS:-3}" \
      -o jsonl "$@" > "$out.jsonl" 2> "$out.log" || status=$?
  kill "$sampler" 2>/dev/null || true; wait "$sampler" 2>/dev/null || true
  echo "vram_peak_mib=$(cat "$out.vram" 2>/dev/null) ram_peak_mib=$(( $(tail -1 "$out.rss") / 1024 )) exit=$status" > "$out.mem"
  rm -f "$out.vram" "$out.rss"
  echo "== $label kv=$kv: $(cat "$out.mem")"
  python3 - "$out.jsonl" <<'PY'
import json, sys
for line in open(sys.argv[1]):
    line = line.strip()
    if not line.startswith("{"): continue
    r = json.loads(line)
    kind = "prompt" if r.get("n_gen", 0) == 0 else "gen"
    print(f"  depth {r.get('n_depth', 0):>6}  {kind:<6} {r['avg_ts']:8.1f} t/s  (±{r.get('stddev_ts', 0):.1f})")
PY
done
