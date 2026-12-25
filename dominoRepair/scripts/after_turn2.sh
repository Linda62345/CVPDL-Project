#!/bin/bash
# 第二回合 Goal Force 跑完之後的整串工作（一次只用一張 GPU，依序執行）：
#   1) 子題 2：整理 M1/M3 影片、追蹤、M2（VACE + 原始外觀參考）、M4 狀態鎖、評分
#   2) 子題 1：ball_push 用修正後的姿態先驗重跑 pose_hint / paste / paste_vace
#   3) 自己在 16 GB 上跑官方骨牌場景（seed 0），再跑子題 1 全流程
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
cd "$REPO"
T2=dominoRepair/experiments/02_two_turn
OFF=dominoRepair/experiments/01_official_repair

for v in M1 M3; do
  src=$(ls $T2/gf_outputs/step-3000_${v}_*seed_0.mp4 2>/dev/null | head -1)
  [ -n "$src" ] && cp -n "$src" "$T2/$v.mp4"
done
echo "[after] topic2 $(date +%T)"
bash dominoRepair/scripts/run_topic2.sh $T2 $OFF/domino_push/orig.mp4 $OFF/domino_push/orig_tracks.npz

echo "[after] ball_push rerun $(date +%T)"
for m in pose_hint paste paste_vace; do
  mkdir -p $OFF/ball_push/prefix_v1
  for f in $OFF/ball_push/${m}.* $OFF/ball_push/${m}_*; do [ -e "$f" ] && mv "$f" $OFF/ball_push/prefix_v1/; done
done
bash dominoRepair/scripts/run_topic1.sh $OFF/ball_push/orig.mp4 $OFF/ball_push pose_hint paste paste_vace

echo "[after] own Goal Force baseline $(date +%T)"
OWN=dominoRepair/experiments/03_own_goalforce
bash dominoRepair/scripts/run_goalforce.sh $OWN/gf_outputs "0" \
  goal-force/datasets/examples/multi-object-collision/_ballthendominos_obj1_prompt1.csv
src=$(ls $OWN/gf_outputs/*seed_0.mp4 2>/dev/null | head -1)
if [ -n "$src" ]; then
  goal-force/.venv-tools/bin/python - "$src" "$OWN/seed0_trim16.mp4" <<'EOF'
import sys; sys.path.insert(0, "dominoRepair/tools")
from common import read_video, write_video
fr, fps = read_video(sys.argv[1]); write_video(sys.argv[2], fr[16:], fps)
EOF
  bash dominoRepair/scripts/run_topic1.sh $OWN/seed0_trim16.mp4 $OWN/seed0
fi
echo "[after] all done $(date +%T)"
