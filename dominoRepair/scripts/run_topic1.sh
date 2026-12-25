#!/bin/bash
# 子題 1 全流程（對一支 Goal Force 原版影片）：
#   SAM2 追蹤原版 → 每個修復方法各跑一次 → 每支輸出用同一組骨牌 ID 重新追蹤 → 評分
# 用法：bash dominoRepair/scripts/run_topic1.sh <orig.mp4> <out_dir> [methods...]
# 預設方法：paste fixed_ref pose_ref pose_hint paste_vace inpaint_only
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
PY="$REPO/goal-force/venv/bin/python"
TOOLS="$REPO/dominoRepair/tools"
ORIG=$(realpath "$1"); OUT=$(realpath -m "$2"); shift 2
METHODS=("$@"); [ ${#METHODS[@]} -eq 0 ] && METHODS=(paste fixed_ref pose_ref pose_hint paste_vace inpaint_only)
mkdir -p "$OUT"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

# 1. 原版追蹤 + 評分
[ -f "$OUT/orig_tracks.npz" ] || "$PY" "$TOOLS/track.py" --video "$ORIG" --out "$OUT/orig_tracks.npz"
cp -n "$ORIG" "$OUT/orig.mp4"
"$PY" "$TOOLS/evaluate.py" --video "$OUT/orig.mp4" --tracks "$OUT/orig_tracks.npz" \
  --ref_tracks "$OUT/orig_tracks.npz" --out "$OUT/orig_eval.json" > /dev/null

# 2. 每個方法
for m in "${METHODS[@]}"; do
  if [ ! -f "$OUT/$m.mp4" ]; then
    echo "[topic1] repair $m $(date +%T)"
    "$PY" "$TOOLS/repair.py" --video "$OUT/orig.mp4" --tracks "$OUT/orig_tracks.npz" \
      --method "$m" --out "$OUT/$m.mp4" --save_debug || { echo "[topic1] FAILED $m"; continue; }
  fi
  [ -f "$OUT/${m}_tracks.npz" ] || "$PY" "$TOOLS/track.py" --video "$OUT/$m.mp4" \
      --out "$OUT/${m}_tracks.npz" --init "$OUT/orig_tracks.npz"
  "$PY" "$TOOLS/evaluate.py" --video "$OUT/$m.mp4" --tracks "$OUT/${m}_tracks.npz" \
    --ref_tracks "$OUT/orig_tracks.npz" --out "$OUT/${m}_eval.json" > /dev/null
done
"$PY" "$TOOLS/summarize.py" "$OUT"
