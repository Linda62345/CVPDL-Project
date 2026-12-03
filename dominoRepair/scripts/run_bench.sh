#!/bin/bash
# 有真值的瑕疵基準：對一支 Goal Force 影片加 4 種失真 → 追蹤 → 偵測 + 修復 → 和原版比。
# 用法：bash dominoRepair/scripts/run_bench.sh <orig.mp4> <orig_tracks.npz> <out_dir> [post methods...]
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
PY="$REPO/goal-force/venv/bin/python"; TOOLS="$REPO/dominoRepair/tools"
ORIG=$(realpath "$1"); TR=$(realpath "$2"); OUT=$(realpath -m "$3"); shift 3
METHODS=("$@"); [ ${#METHODS[@]} -eq 0 ] && METHODS=(anchor vace_ref vace_inpaint)
mkdir -p "$OUT"; cd "$OUT"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
for k in blur melt vanish smear; do
  [ -f "$k.mp4" ] || "$PY" "$TOOLS/degrade.py" --video "$ORIG" --tracks "$TR" --kind $k --out_dir .
  [ -f "${k}_tracks.npz" ] || "$PY" "$TOOLS/track.py" --video $k.mp4 --out ${k}_tracks.npz --init "$TR"
  "$PY" "$TOOLS/bench_eval.py" --gt "$ORIG" --bench_dir . --kind $k --video $k.mp4 --out ${k}__degraded_bench.json
  for m in "${METHODS[@]}"; do
    [ -f "${k}__$m.mp4" ] || "$PY" "$TOOLS/fix.py" --video $k.mp4 --tracks ${k}_tracks.npz --out ${k}__$m.mp4 \
        --post $m --shape none --save_debug || { echo "[bench] FAILED $k $m"; continue; }
    "$PY" "$TOOLS/bench_eval.py" --gt "$ORIG" --bench_dir . --kind $k --video ${k}__$m.mp4 \
        --fix_json ${k}__$m.json --out ${k}__${m}_bench.json
  done
done
