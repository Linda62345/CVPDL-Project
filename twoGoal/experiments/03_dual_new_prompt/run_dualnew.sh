#!/bin/bash
# dual_new_prompt 批次：pool1–8（1–4 開侖、5–8 接力），雙箭頭（--merge_rows），caption 寫出「母球撞 A 再撞 B」的路徑，seed 0。
# 用法：nohup bash run_dualnew.sh > logs/nohup.out 2>&1 &     （約 8 × 21 分鐘 + 載入 5 分鐘 ≈ 3 小時）
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
OUT=$HERE/outputs; LOG=$HERE/logs/run_dualnew.log; mkdir -p "$OUT" "$HERE/logs"
CSVS=(); for s in pool1 pool2 pool3 pool4 pool5 pool6b pool7 pool8; do CSVS+=("$HERE/data/${s}_dualnew.csv"); done
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
for attempt in 1 2 3; do
  echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
  python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
    --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
    --merge_rows --output_dir "$OUT" --example_paths "${CSVS[@]}" >> "$LOG" 2>&1
  rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
  [ $rc -eq 0 ] && break
done
echo "DONE videos=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)/8 exit=$rc $(date '+%F %T')" >> "$LOG"
