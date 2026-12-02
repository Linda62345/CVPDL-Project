#!/bin/bash
# 規劃器 v2 的影片：B1v2（目標力）、B2v2（直接力）、B1delay（目標力光點延後到撞擊幀，--delay_goal）
# 只跑規劃可行的場景（data/ 裡有 CSV 的），seed 0 1 2。輸出 outputs/<tag>/，log：logs/run_<tag>.log
# 用法：setsid nohup bash run_v2.sh > logs/nohup.out 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
mkdir -p "$HERE/logs"
while pgrep -f "^python scripts/inference/inference_goal_force.py" >/dev/null; do sleep 60; done
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
for TAG in B2v2 B1v2 B1delay; do
  OUT=$HERE/outputs/$TAG; LOG=$HERE/logs/run_${TAG}.log; mkdir -p "$OUT"
  CSVS=("$HERE"/data/*_${TAG}.csv)
  EXTRA=(); [ "$TAG" = "B1delay" ] && EXTRA=(--delay_goal)
  N=$(( ${#CSVS[@]} * 3 ))
  for attempt in 1 2 3; do
    echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
    python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 1 2 \
      --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
      --output_dir "$OUT" "${EXTRA[@]}" --example_paths "${CSVS[@]}" >> "$LOG" 2>&1
    rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
    [ $rc -eq 0 ] && break
  done
  echo "DONE tag=$TAG videos=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)/$N exit=$rc $(date '+%F %T')" >> "$LOG"
  echo "[$(date '+%F %T')] $TAG done" >> "$HERE/logs/queue.log"
done
