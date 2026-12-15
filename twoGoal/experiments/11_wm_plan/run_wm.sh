#!/bin/bash
# 11 GF-WM 規劃的影片（2026-12-04）。等 caption 對照跑完才開始。seed 0，存第 20 步預覽。
#   第 1 批 main：你原本的箭頭，8 個場景（GF-WM 預測比較有機會的先跑，pool1、pool3 預測幾乎做不到，放最後）
#   第 2 批 pair：只換 B 的箭頭，pool7、pool5、pool4、pool2（推法和 main 幾乎一樣、檔名會相同，所以分開輸出資料夾）
# 22:00 這台電腦要還，跑不完的就沒有。
# 用法：setsid nohup bash run_wm.sh > logs/nohup_wm.out 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
mkdir -p "$HERE/logs"
sleep 5
while pgrep -f "^python scripts/inference/inference_goal_force.py" >/dev/null; do sleep 30; done
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
run() {  # $1 = 名稱, $2.. = CSV
  local name=$1; shift
  local OUT=$HERE/outputs/$name; mkdir -p "$OUT"
  echo "[$(date '+%F %T')] $name start ($# csv)" >> "$HERE/queue.log"
  python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
    --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
    --output_dir "$OUT" --preview_steps 20 --example_paths "$@" >> "$HERE/logs/run_$name.log" 2>&1
  echo "[$(date '+%F %T')] $name done exit=$? videos=$(ls $OUT/*-with-prompt.mp4 2>/dev/null | wc -l)/$#" >> "$HERE/queue.log"
}
D=$HERE/data
run main $D/pool7_main.csv $D/pool5_main.csv $D/pool4_main.csv $D/pool2_main.csv $D/pool8_main.csv $D/pool6b_main.csv $D/pool1_main.csv $D/pool3_main.csv
run pair $D/pool7_pair.csv $D/pool5_pair.csv $D/pool4_pair.csv $D/pool2_pair.csv
