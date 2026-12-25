#!/bin/bash
# 「偵測 + 換 seed 重生成」：對每個 seed 的 Goal Force 結果追蹤、偵測、評分，用來挑出沒有瑕疵的版本。
# 用法：bash dominoRepair/scripts/run_resample.sh <gf_outputs 資料夾> <輸出資料夾>
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd); cd "$REPO"
PY=goal-force/venv/bin/python; TOOLS=dominoRepair/tools
GF=$1; OUT=$2
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
for v in "$GF"/*seed_[0-9]*.mp4; do
  case "$v" in *-with-prompt.mp4|*-control-signal.mp4) continue;; esac
  s=$(echo "$v" | sed -E 's/.*seed_([0-9]+)\.mp4/\1/'); d=$OUT/seed$s; mkdir -p "$d"
  [ -f "$d/orig.mp4" ] || cp "$v" "$d/orig.mp4"
  [ -f "$d/orig_tracks.npz" ] || $PY $TOOLS/track.py --video "$d/orig.mp4" --out "$d/orig_tracks.npz"
  [ -f "$d/detect.json" ] || $PY $TOOLS/detect.py --video "$d/orig.mp4" --tracks "$d/orig_tracks.npz" --out "$d/detect.json" > /dev/null
  [ -f "$d/orig_eval.json" ] || $PY $TOOLS/evaluate.py --video "$d/orig.mp4" --tracks "$d/orig_tracks.npz" --ref_tracks "$d/orig_tracks.npz" --out "$d/orig_eval.json" > /dev/null
  [ -f "$d/new_obj.json" ] || $PY $TOOLS/twoturn.py evaluate --video "$d/orig.mp4" --tracks "$d/orig_tracks.npz" --t1_tracks "$d/orig_tracks.npz" --out "$d/new_obj.json" > /dev/null
  echo "seed $s done"
done
