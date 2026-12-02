#!/bin/bash
# 補跑其他 6 個場景（2026-12-03 使用者：每個場景都要跑、允許碰邊、一個 pool 一個資料夾）
# 規劃：make_plan_v2_inputs.py（先找不碰邊，沒有才允許碰邊 1–2 次；做不到的也用最佳努力）
# 順序：B2v2（全部場景）→ B1v2 → B1delay；seed 0 1 2；每支都存第 20 步的預覽（給 08 提早驗證）。
# 輸出：outputs/<場景>/<條件>/，log：logs/all_<場景>_<條件>.log，進度：logs/queue_all.log
# 等 09_alt_goal 那批（B2orig done）跑完才開始。
# 用法：setsid nohup bash run_all_scenes.sh > logs/nohup_all.out 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
Q9=$HERE/../09_alt_goal/logs/queue.log
mkdir -p "$HERE/logs"
until grep -q "B2orig done" "$Q9" 2>/dev/null; do sleep 120; done
while pgrep -f "^python scripts/inference/inference_goal_force.py" >/dev/null; do sleep 60; done
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
SCENES=(pool5 pool6b pool2 pool3 pool8 pool1)
for TAG in B2v2 B1v2 B1delay; do
  for SC in "${SCENES[@]}"; do
    CSV=$HERE/data/${SC}_${TAG}.csv; [ -f "$CSV" ] || continue
    OUT=$HERE/outputs/$SC/$TAG; LOG=$HERE/logs/all_${SC}_${TAG}.log; mkdir -p "$OUT"
    EXTRA=(); [ "$TAG" = "B1delay" ] && EXTRA=(--delay_goal)
    for attempt in 1 2 3; do
      echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
      python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 1 2 \
        --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
        --output_dir "$OUT" "${EXTRA[@]}" --preview_steps 20 --example_paths "$CSV" >> "$LOG" 2>&1
      rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
      [ $rc -eq 0 ] && break
    done
    echo "[$(date '+%F %T')] $SC $TAG done videos=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)/3 exit=$rc" >> "$HERE/logs/queue_all.log"
  done
done
echo "[$(date '+%F %T')] ALL done" >> "$HERE/logs/queue_all.log"
