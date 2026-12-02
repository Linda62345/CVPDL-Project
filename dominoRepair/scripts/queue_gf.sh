#!/bin/bash
# 等權重下載完、GPU 空出來之後，依序跑 Goal Force：
#   1) 子題 2 第二回合：M1（原版最後一幀）、M3（修復後最後一幀）
#   2) 自己在 16 GB 上重跑官方骨牌場景（子題 1 的額外測試影片）
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
cd "$REPO"
W=goal-force/models/Wan-AI/Wan2.2-I2V-A14B
until [ "$(ls $W/high_noise_model/*.safetensors $W/low_noise_model/*.safetensors 2>/dev/null | grep -c 'of-00006')" -eq 12 ] \
      && [ -f goal-force/checkpoints/goal_force/step-3000.safetensors ]; do sleep 30; done
echo "[queue] weights ready $(date +%T)"
until [ -f dominoRepair/experiments/01_official_repair/ball_push/summary.md ]; do sleep 30; done
echo "[queue] GPU free $(date +%T)"

T2=dominoRepair/experiments/02_two_turn
bash dominoRepair/scripts/run_goalforce.sh $T2/gf_outputs "0" \
  $T2/inputs/M1_lastframe.csv $T2/inputs/M3_repaired_lastframe.csv
echo "[queue] turn-2 done $(date +%T)"

bash dominoRepair/scripts/run_goalforce.sh dominoRepair/experiments/03_own_goalforce/gf_outputs "0 1" \
  goal-force/datasets/examples/multi-object-collision/_ballthendominos_obj1_prompt1.csv
echo "[queue] baseline done $(date +%T)"
