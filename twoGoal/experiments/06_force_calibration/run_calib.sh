#!/bin/bash
# 力道校準：16 支（2 場景 × (5 直接力 + 3 目標力)），seed 0。輸出 outputs/，log：logs/run_calib.log
# 用法：nohup bash run_calib.sh > logs/nohup.out 2>&1 &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
OUT=$HERE/outputs; LOG=$HERE/logs/run_calib.log; mkdir -p "$OUT" "$HERE/logs"
CSVS=(); for f in "$HERE"/data/*.csv; do CSVS+=("$f"); done
while pgrep -f "^python scripts/inference/inference_goal_force.py" >/dev/null; do sleep 60; done
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
for attempt in 1 2 3; do
  echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
  python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
    --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
    --output_dir "$OUT" --example_paths "${CSVS[@]}" >> "$LOG" 2>&1
  rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
  [ $rc -eq 0 ] && break
done
echo "DONE tag=calib videos=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)/${#CSVS[@]} exit=$rc $(date '+%F %T')" >> "$LOG"
