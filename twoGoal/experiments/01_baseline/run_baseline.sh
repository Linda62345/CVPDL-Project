#!/bin/bash
# 用法：bash run_baseline.sh <caption類型: goal|order>
# 跑 arrowA + arrowB 兩種箭頭（8 場景 × 2 = 16 支），seed 0，模型只載入一次。
# 輸出：baseline/outputs/<caption類型>/   log：baseline/logs/
# 中途失敗會整批重跑（腳本會跳過已完成的影片），最多重試 2 次。
set -u
CAP=${1:?caption type: goal or order}
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$HERE/../../../goal-force
OUT=$HERE/outputs/$CAP
LOG=$HERE/logs/run_${CAP}.log
mkdir -p "$OUT" "$HERE/logs"

CSVS=()
for v in arrowA arrowB; do
  for s in pool1 pool2 pool3 pool4 pool5 pool6b pool7 pool8; do
    CSVS+=("$HERE/data/${s}_${v}_${CAP}.csv")
  done
done

cd "$GF"
source venv/bin/activate
export VRAM_LIMIT_GB=16
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export PYTHONUNBUFFERED=1

for attempt in 1 2 3; do
  echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
  python scripts/inference/inference_goal_force.py \
    --device_id 0 --world_size 1 \
    --seeds 0 \
    --control_signal_type goal_force \
    --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
    --output_dir "$OUT" \
    --example_paths "${CSVS[@]}" >> "$LOG" 2>&1
  rc=$?
  echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
  [ $rc -eq 0 ] && break
done
n=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)
echo "DONE caption=$CAP videos=$n/16 exit=$rc $(date '+%F %T')" >> "$LOG"
