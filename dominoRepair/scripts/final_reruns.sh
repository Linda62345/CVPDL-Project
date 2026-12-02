#!/bin/bash
# 修正後重跑（舊版本移到 v1/、v2/ 子資料夾保留做比較）：
#   - 子題 2 M2：被遮擋的骨牌貼圖改借乾淨鄰居（修正紅球污染）
#   - 子題 1 ball_push：借來的倒下姿態不早於骨牌自己倒下的時間（修正倒塌時間被提前）
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
cd "$REPO"
T2=dominoRepair/experiments/02_two_turn
OFF=dominoRepair/experiments/01_official_repair

mkdir -p $T2/M2_v1
for f in $T2/M2.* $T2/M2_*; do [ -f "$f" ] && mv "$f" $T2/M2_v1/; done
echo "[final] topic2 M2 $(date +%T)"
bash dominoRepair/scripts/run_topic2.sh $T2 $OFF/domino_push/orig.mp4 $OFF/domino_push/orig_tracks.npz

mkdir -p $OFF/ball_push/v2
for m in pose_hint paste paste_vace; do
  for f in $OFF/ball_push/${m}.* $OFF/ball_push/${m}_*; do [ -f "$f" ] && mv "$f" $OFF/ball_push/v2/; done
done
echo "[final] ball_push $(date +%T)"
bash dominoRepair/scripts/run_topic1.sh $OFF/ball_push/orig.mp4 $OFF/ball_push pose_hint paste paste_vace
echo "[final] all done $(date +%T)"
