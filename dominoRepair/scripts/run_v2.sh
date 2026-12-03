#!/bin/bash
# 修復 v2（像素證據偵測 + anchor / VACE）在真的 Goal Force 影片上的全流程。
#   1) 子題 1：官方兩支 + 自己跑的一支 → fix.py → 追蹤 → 評分
#   2) 子題 2：M1 / M3 第二回合 + fix.py（A 組 = static_ids）→ 評分
#   （第 3 步 M3v2 在 run_v2_turn2.sh，先人工看過第一回合修復結果再決定用哪一個）
# 用法：bash dominoRepair/scripts/run_v2.sh
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
cd "$REPO"
PY=goal-force/venv/bin/python; TOOLS=dominoRepair/tools
OFF=dominoRepair/experiments/01_official_repair
V2=dominoRepair/experiments/05_fix_v2
T2=dominoRepair/experiments/02_two_turn
T1TR=$OFF/domino_push/orig_tracks.npz
A_IDS="0 1 2 3 4 5 31 32 33"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

fix_eval() {  # $1 dir, $2 input video, $3 tracks, $4 name, $5 shape method
  local d=$1 name=$4
  mkdir -p "$d"
  [ -f "$d/orig.mp4" ] || cp "$2" "$d/orig.mp4"
  [ -f "$d/orig_tracks.npz" ] || cp "$3" "$d/orig_tracks.npz"
  [ -f "$d/orig_eval.json" ] || $PY $TOOLS/evaluate.py --video "$d/orig.mp4" --tracks "$d/orig_tracks.npz" --ref_tracks "$d/orig_tracks.npz" --out "$d/orig_eval.json" > /dev/null
  [ -f "$d/$name.mp4" ] || $PY $TOOLS/fix.py --video "$d/orig.mp4" --tracks "$d/orig_tracks.npz" --out "$d/$name.mp4" --shape "$5" --save_debug
  [ -f "$d/${name}_tracks.npz" ] || $PY $TOOLS/track.py --video "$d/$name.mp4" --out "$d/${name}_tracks.npz" --init "$d/orig_tracks.npz"
  $PY $TOOLS/evaluate.py --video "$d/$name.mp4" --tracks "$d/${name}_tracks.npz" --ref_tracks "$d/orig_tracks.npz" --out "$d/${name}_eval.json" > /dev/null
}

echo "[v2] topic1 $(date +%T)"
for s in domino_push ball_push; do
  for sh in erase transplant transplant_vace fixed_ref; do
    fix_eval $V2/$s $OFF/$s/orig.mp4 $OFF/$s/orig_tracks.npz v2_$sh $sh
  done
done
fix_eval $V2/own_seed0 dominoRepair/experiments/03_own_goalforce/seed0/orig.mp4 \
  dominoRepair/experiments/03_own_goalforce/seed0/orig_tracks.npz v2_fixed_ref fixed_ref

echo "[v2] topic2 post-hoc $(date +%T)"
for v in M1 M3; do
  [ -f $T2/${v}_fix.mp4 ] || $PY $TOOLS/fix.py --video $T2/$v.mp4 --tracks $T2/${v}_tracks.npz --out $T2/${v}_fix.mp4 \
      --static_ids $A_IDS --shape transplant --save_debug
  [ -f $T2/${v}_fix_tracks.npz ] || $PY $TOOLS/track.py --video $T2/${v}_fix.mp4 --out $T2/${v}_fix_tracks.npz --init_last $T1TR
  $PY $TOOLS/twoturn.py evaluate --video $T2/${v}_fix.mp4 --tracks $T2/${v}_fix_tracks.npz --t1_tracks $T1TR --out $T2/${v}_fix_eval2.json > /dev/null
done

echo "[v2] all done $(date +%T)"
