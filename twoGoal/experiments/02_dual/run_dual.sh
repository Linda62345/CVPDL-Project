#!/bin/bash
# 雙箭頭（零樣本）批次：先 goal 再 order，每批 9 個場景（含 pool4chain），seed 0。
# 用法：nohup bash run_dual.sh > logs/nohup.out 2>&1 &
# 輸出：outputs/<caption>/   log：logs/run_<caption>.log。失敗會整批重跑（已完成的影片會跳過），最多 3 次。
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
SCENES="pool1 pool2 pool3 pool4 pool4chain pool5 pool6b pool7 pool8"
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
for CAP in goal order; do
  OUT=$HERE/outputs/$CAP; LOG=$HERE/logs/run_${CAP}.log; mkdir -p "$OUT" "$HERE/logs"
  CSVS=(); for s in $SCENES; do CSVS+=("$HERE/data/${s}_dual_${CAP}.csv"); done
  for attempt in 1 2 3; do
    echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
    python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
      --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
      --merge_rows --output_dir "$OUT" --example_paths "${CSVS[@]}" >> "$LOG" 2>&1
    rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
    [ $rc -eq 0 ] && break
  done
  n=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)
  echo "DONE caption=$CAP videos=$n/9 exit=$rc $(date '+%F %T')" >> "$LOG"
done
