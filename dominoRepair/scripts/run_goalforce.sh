#!/bin/bash
# 跑 Goal Force（共用的 goal-force/ + patch），16 GB GPU 版設定。
# 用法：bash dominoRepair/scripts/run_goalforce.sh <output_dir> "<seeds>" <csv> [<csv> ...]
#   csv 路徑相對於 repo 根目錄或絕對路徑都可以
# 環境變數：VRAM_LIMIT_GB（預設 8；RTX 4070 Ti SUPER 16 GB 上測試）、GF_EXTRA（額外參數，例：--repaint_video ... --repaint_mask ...）
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
OUT=$(realpath -m "$1"); SEEDS=$2; shift 2
CSVS=(); for c in "$@"; do CSVS+=("$(realpath "$c")"); done
mkdir -p "$OUT"
cd "$REPO/goal-force"
VRAM_LIMIT_GB=${VRAM_LIMIT_GB:-8} PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
venv/bin/python scripts/inference/inference_goal_force.py \
  --device_id 0 --world_size 1 --seed 0 --seeds $SEEDS \
  --control_signal_type goal_force \
  --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
  --output_dir "$OUT" \
  --example_paths "${CSVS[@]}" ${GF_EXTRA:-}
