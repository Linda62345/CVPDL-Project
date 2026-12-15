#!/bin/bash
# 提早驗證的預覽實驗（research_plan_v5）：B2v2 的 pool4、pool7 × seed 0/1/2 重新生成，
# 在去噪第 5/10/15/20/30 步把模型當下預測的完整影片解碼存下來（--preview_steps），最後的影片不受影響。
# 等 07_plan_v2 那批（B1delay done）跑完才開始。輸出 outputs/preview_B2v2/，log：logs/run_preview.log
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
Q=$HERE/../07_plan_v2/logs/queue.log
until grep -q "B1delay done" "$Q" 2>/dev/null; do sleep 120; done
while pgrep -f "^python scripts/inference/inference_goal_force.py" >/dev/null; do sleep 60; done
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
OUT=$HERE/outputs/preview_B2v2; LOG=$HERE/logs/run_preview.log; mkdir -p "$OUT"
CSVS=("$HERE"/../07_plan_v2/data/*_B2v2.csv)
for attempt in 1 2 3; do
  echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
  python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 1 2 \
    --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
    --output_dir "$OUT" --preview_steps 5 10 15 20 30 --example_paths "${CSVS[@]}" >> "$LOG" 2>&1
  rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
  [ $rc -eq 0 ] && break
done
echo "DONE tag=preview videos=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)/6 previews=$(ls "$OUT"/*-preview_step*.mp4 2>/dev/null | wc -l)/30 exit=$rc $(date '+%F %T')" >> "$LOG"
