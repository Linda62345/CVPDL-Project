#!/bin/bash
# 11 caption 對照：同推法、同 seed（0），caption 換成通用描述。對照組是 10 學習式規劃器的成功影片（S10 pool2 46°、S11 pool7 131°、S12 pool8 15°）。
# 用法：setsid nohup bash run.sh > logs/nohup.out 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../../goal-force" && pwd)
while pgrep -f "^python scripts/inference/inference_goal_force.py" >/dev/null; do sleep 30; done
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
OUT=$HERE/outputs LOG=$HERE/logs/run.log
python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
  --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
  --output_dir "$OUT" --preview_steps 20 --example_paths $(ls $HERE/data/*.csv) >> "$LOG" 2>&1
echo "[$(date '+%F %T')] caption_ablation done exit=$? videos=$(ls $OUT/*-with-prompt.mp4 2>/dev/null | wc -l)/3" >> "$HERE/../queue.log"
