#!/bin/bash
# 局部重畫（masked regeneration）的後處理：把生成結果只貼回遮罩內 → 追蹤 → 偵測 → 評分。
# 用法：bash dominoRepair/scripts/run_regen.sh <原影片(81幀)> <mask.npy> <輸出資料夾> <trim> <生成影片...>
#   trim：去掉開頭幾幀（官方 gallery 影片前 16 幀有箭頭 → 16；自己生成的 → 0）
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
ORIG=$(realpath "$1"); MASK=$(realpath "$2"); OUT=$(realpath -m "$3"); TRIM=$4; shift 4
GENS=(); for g in "$@"; do GENS+=("$(realpath "$g")"); done
cd "$REPO"; PY=goal-force/venv/bin/python; TOOLS=dominoRepair/tools
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
mkdir -p "$OUT"
for g in "${GENS[@]}"; do
  n=$(basename "$g" .mp4 | sed -E 's/.*__seed_([0-9]+)__(.*)/\2_seed\1/')
  [ -f "$OUT/$n.mp4" ] || $PY $TOOLS/regen.py composite --orig "$ORIG" --gen "$g" --mask "$MASK" --out "$OUT/$n.mp4" --trim "$TRIM"
  if [ "${NO_TRACK:-0}" != 1 ]; then
    [ -f "$OUT/${n}_tracks.npz" ] || $PY $TOOLS/track.py --video "$OUT/$n.mp4" --out "$OUT/${n}_tracks.npz" > /dev/null 2>&1
    [ -f "$OUT/${n}_tracks.npz" ] && $PY $TOOLS/detect.py --video "$OUT/$n.mp4" --tracks "$OUT/${n}_tracks.npz" --out "$OUT/${n}_detect.json" 2>&1 | grep "\[detect\]"
    [ -f "$OUT/${n}_tracks.npz" ] && $PY $TOOLS/evaluate.py --video "$OUT/$n.mp4" --tracks "$OUT/${n}_tracks.npz" --ref_tracks "$OUT/${n}_tracks.npz" --out "$OUT/${n}_eval.json" > /dev/null 2>&1
  fi
  echo "[regen] $n done"
done
