#!/bin/bash
# 子題 2：用 v2 修復後的第一回合終幀跑新的第二回合（M3v2，Goal Force 約 52 分鐘）→ 追蹤 → 修復 → 評分
# 用法：bash dominoRepair/scripts/run_v2_turn2.sh <修復後的第一回合影片.mp4>
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
cd "$REPO"
PY=goal-force/venv/bin/python; TOOLS=dominoRepair/tools
OFF=dominoRepair/experiments/01_official_repair
T2=dominoRepair/experiments/02_two_turn
T1TR=$OFF/domino_push/orig_tracks.npz
T1FIX=$(realpath "$1")
A_IDS="0 1 2 3 4 5 31 32 33"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

echo "[v2] topic2 M3v2 (Goal Force) $(date +%T)"
$PY $TOOLS/twoturn.py make_input --video "$T1FIX" --out_dir $T2/inputs --name M3v2_fixed_lastframe \
  --x 483 --y 258 --angle 180 --force 350 \
  --caption "A standing domino in the back row is pushed to the left and topples, knocking over the next dominoes in a chain reaction toward the arch. The dominoes that already fell stay lying flat on the pool table."
if ! ls $T2/gf_outputs/step-3000_M3v2_*seed_0.mp4 > /dev/null 2>&1; then
  bash dominoRepair/scripts/run_goalforce.sh $T2/gf_outputs "0" $T2/inputs/M3v2_fixed_lastframe.csv
fi
src=$(ls $T2/gf_outputs/step-3000_M3v2_*seed_0.mp4 2>/dev/null | grep -v -e control -e prompt | head -1)
if [ -n "$src" ]; then
  cp -n "$src" $T2/M3v2.mp4
  [ -f $T2/M3v2_tracks.npz ] || $PY $TOOLS/track.py --video $T2/M3v2.mp4 --out $T2/M3v2_tracks.npz --init_last $T1TR
  $PY $TOOLS/twoturn.py evaluate --video $T2/M3v2.mp4 --tracks $T2/M3v2_tracks.npz --t1_tracks $T1TR --out $T2/M3v2_eval2.json > /dev/null
  [ -f $T2/M3v2_fix.mp4 ] || $PY $TOOLS/fix.py --video $T2/M3v2.mp4 --tracks $T2/M3v2_tracks.npz --out $T2/M3v2_fix.mp4 \
      --static_ids $A_IDS --shape transplant --save_debug
  [ -f $T2/M3v2_fix_tracks.npz ] || $PY $TOOLS/track.py --video $T2/M3v2_fix.mp4 --out $T2/M3v2_fix_tracks.npz --init_last $T1TR
  $PY $TOOLS/twoturn.py evaluate --video $T2/M3v2_fix.mp4 --tracks $T2/M3v2_fix_tracks.npz --t1_tracks $T1TR --out $T2/M3v2_fix_eval2.json > /dev/null
fi
echo "[v2-turn2] done $(date +%T)"
