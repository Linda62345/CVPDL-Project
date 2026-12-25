#!/usr/bin/env bash
# Goal Force clips for the comparison. Usage: bash run_goal_force.sh original|physics_guided OUT_DIR [SEEDS] [PIPELINE_OUT]
#   original        released model and its own control signal
#   physics_guided  same weights; the control map is drawn from the trajectory simulated by run_pipeline.sh (PIPELINE_OUT)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); : "${GOAL_FORCE_DIR:?source env.sh first}"
py=${PYTHON:-python}; mode=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); seeds=${3:-0}
if [ "$mode" = physics_guided ]; then
  run=$(cd "${4:?PIPELINE_OUT required}" && pwd); inputs=$out/inputs
  caption=$("$py" -c "import csv,sys; print(next(csv.DictReader(open(sys.argv[1])))['caption'])" "$here/../data/goal_force_inputs/physics_guided/scene_01.csv")
  "$py" "$here/prepare_control.py" "$run/run" "$run/frames" view_+12 "$inputs" 180 "$caption"
  export GF_CONTROL_DIR=$inputs/control
else
  unset GF_CONTROL_DIR; inputs=$(cd "$here/../data/goal_force_inputs/original" && pwd)
fi
cd "$GOAL_FORCE_DIR"
export PYTHONPATH=$PWD VRAM_LIMIT_GB=${VRAM_LIMIT_GB:-16} PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
"$py" "$here/inference_goal_force_physctl.py" --device_id 0 --world_size 1 --seeds $seeds --control_signal_type goal_force \
  --model_ckpt_path checkpoints/goal_force/step-3000.safetensors --output_dir "$out/videos" --example_paths "$inputs"/scene_*.csv
