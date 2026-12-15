#!/bin/bash
# 補跑（2026-12-03 使用者同意的精簡版，14 支）：
#   B2v2：還沒跑過的 6 個場景（允許碰邊的規劃），seed 0
#   B2naive：8 個場景，母球直接瞄準 A（對照組，make_naive_inputs.py），seed 0
# 每支存第 20 步的預覽。一個條件只載入一次模型（輸出先放 outputs/_run_<條件>/），跑完再搬到 outputs/<場景>/<條件>/。
# 等 09_alt_goal 那批（B2orig done）跑完才開始。log：logs/all_<條件>.log，進度：logs/queue_all.log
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
run_tag() {  # $1 = 條件，其餘 = CSV
  local TAG=$1; shift
  local OUT=$HERE/outputs/_run_$TAG LOG=$HERE/logs/all_${TAG}.log rc=1; mkdir -p "$OUT"
  for attempt in 1 2 3; do
    echo "===== attempt $attempt  $(date '+%F %T') =====" >> "$LOG"
    python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
      --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
      --output_dir "$OUT" --preview_steps 20 --example_paths "$@" >> "$LOG" 2>&1
    rc=$?; echo "===== attempt $attempt exit=$rc  $(date '+%F %T') =====" >> "$LOG"
    [ $rc -eq 0 ] && break
  done
  local N=$(ls "$OUT"/*-with-prompt.mp4 2>/dev/null | wc -l)
  python "$HERE/organize_by_pool.py" "$OUT" "$TAG" >> "$LOG" 2>&1
  echo "[$(date '+%F %T')] $TAG done videos=$N/$# exit=$rc" >> "$HERE/logs/queue_all.log"
}
D=$HERE/data
run_tag B2v2 $D/pool5_B2v2.csv $D/pool6b_B2v2.csv $D/pool2_B2v2.csv $D/pool3_B2v2.csv $D/pool8_B2v2.csv $D/pool1_B2v2.csv
run_tag B2naive $D/pool4_B2naive.csv $D/pool7_B2naive.csv $D/pool5_B2naive.csv $D/pool6b_B2naive.csv $D/pool2_B2naive.csv $D/pool3_B2naive.csv $D/pool8_B2naive.csv $D/pool1_B2naive.csv
echo "[$(date '+%F %T')] ALL done" >> "$HERE/logs/queue_all.log"
