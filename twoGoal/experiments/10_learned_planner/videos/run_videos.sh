#!/bin/bash
# 學習式規劃器的影片（2026-12-04，16 支：8 場景 × 2 個推法，seed 0，存第 20 步預覽）。
# 一次載入模型跑完 16 個 CSV，輸出先放 outputs/_run_L/，跑完用 07 的 organize_by_pool.py 搬到 outputs/<場景>/L/。
# 用法：setsid nohup bash run_videos.sh > logs/nohup.out 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../../goal-force" && pwd)
ORG=$HERE/../../07_plan_v2/organize_by_pool.py
while pgrep -f "^python scripts/inference/inference_goal_force.py" >/dev/null; do sleep 60; done
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
OUT=$HERE/outputs/_run_L LOG=$HERE/logs/run_L.log rc=1; mkdir -p "$OUT"
CSVS=$(ls $HERE/data/*.csv)
for attempt in 1 2 3; do
  echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
  python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
    --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
    --output_dir "$OUT" --preview_steps 20 --example_paths $CSVS >> "$LOG" 2>&1
  rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
  [ $rc -eq 0 ] && break
done
N=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)
python "$ORG" "$OUT" L >> "$LOG" 2>&1
echo "[$(date '+%F %T')] L done videos=$N/16 exit=$rc" >> "$HERE/logs/queue.log"
