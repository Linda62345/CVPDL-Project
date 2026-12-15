#!/bin/bash
# 先模擬再生成：等 dual_new_prompt 跑完（GPU 一次只跑一個工作），再依序跑 B1（精確目標力）和 B2（直接力），各 8 支，seed 0。
# 用法：nohup bash run_plan.sh > logs/nohup.out 2>&1 &
# 輸出：outputs/{B1,B2}/   log：logs/run_{B1,B2}.log；失敗整批重跑（跳過已完成），最多 3 次
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
WAITLOG=$HERE/../03_dual_new_prompt/logs/run_dualnew.log
mkdir -p "$HERE/logs"
echo "[$(date '+%F %T')] waiting for dual_new_prompt" >> "$HERE/logs/queue.log"
# 只等「GPU 上沒有別的生成工作」；dual_new_prompt 的 log 存在（本機正在跑）時，也等它出現 DONE
until { [ ! -f "$WAITLOG" ] || grep -qa "^DONE" "$WAITLOG"; } && ! ps -eo args | grep -q "[p]ython scripts/inference/inference_goal_force.py"; do sleep 60; done
echo "[$(date '+%F %T')] dual_new_prompt finished: $(grep -a '^DONE' "$WAITLOG" | tail -1)" >> "$HERE/logs/queue.log"
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
for TAG in B1 B2; do
  OUT=$HERE/outputs/$TAG; LOG=$HERE/logs/run_${TAG}.log; mkdir -p "$OUT"
  CSVS=(); for s in pool1 pool2 pool3 pool4 pool5 pool6b pool7 pool8; do CSVS+=("$HERE/data/${s}_${TAG}.csv"); done
  for attempt in 1 2 3; do
    echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
    python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
      --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
      --output_dir "$OUT" --example_paths "${CSVS[@]}" >> "$LOG" 2>&1
    rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
    [ $rc -eq 0 ] && break
  done
  echo "DONE tag=$TAG videos=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)/8 exit=$rc $(date '+%F %T')" >> "$LOG"
  echo "[$(date '+%F %T')] $TAG done" >> "$HERE/logs/queue.log"
done
