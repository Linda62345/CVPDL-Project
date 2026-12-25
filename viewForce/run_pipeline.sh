#!/usr/bin/env bash
# Photo + push -> physics -> multi-view videos -> verifier.
# Usage: bash run_pipeline.sh OUT_DIR [CONFIG] [ANGLES]     (paths to models come from env.sh, see env.example.sh)
#   INPUTS=dir      scene folders to process (default: data/scenes with the stored table calibration)
#   RECALIBRATE=1   also redo the calibration of the default scenes
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
: "${GOAL_FORCE_DIR:?source env.sh first}" "${SAM3_PATH:?}" "${VGGT_REPO:?}" "${VGGT_WEIGHTS:?}" "${LAMA_PATH:?}"
py=${PYTHON:-python}; out=$1; cfg=${2:-$here/configs/main.json}; angles=${3:-0,12,36,-24}; inputs=${INPUTS:-$here/data/scenes}
export PYTHONUNBUFFERED=1 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
mkdir -p "$out"; run=$out/run
models=("$SAM3_PATH" "$VGGT_REPO" "$VGGT_WEIGHTS" "$LAMA_PATH")
[ -f "$here/pipeline/raster.so" ] || g++ -O3 -shared -fPIC "$here/pipeline/raster.cpp" -o "$here/pipeline/raster.so"
if [ -z "${INPUTS:-}" ] && [ -z "${RECALIBRATE:-}" ]; then
  echo "[1/4] using the calibration of the report (data/calibration)"; plates=$here/data/calibration
else
  echo "[1/4] clean plate and table calibration"
  "$py" "$here/preprocess/common.py" "$inputs" "$out/balls" "$here/configs/preprocess_balls.json" "${models[@]}"
  "$py" "$here/preprocess/table_plate.py" "$inputs" "$out/balls" "$out/plate_raw" "$here/configs/preprocess_plate.json" "${models[@]}"
  "$py" "$here/preprocess/felt_patch.py" "$out/plate_raw" "$out/plate" "$here/configs/preprocess_plate.json"
  plates=$out/plate
fi
echo "[2/4] physics and view projection"
"$py" "$here/pipeline/render.py" "$inputs" "$run" "$cfg" "${models[@]}" "$plates" "--angles=$angles"
echo "[3/4] inpaint unseen regions, assemble videos"
"$py" "$here/pipeline/fill.py" "$run" "$cfg" "$GOAL_FORCE_DIR" "$SAM3_PATH"
ff=$("$py" -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')
"$py" "$here/pipeline/compose.py" "$run" "$cfg" "$SAM3_PATH" "$ff" "$out/frames"
"$py" "$here/pipeline/quality.py" "$run" "$cfg" "$SAM3_PATH"
"$py" "$here/pipeline/plot_physics.py" "$run"
echo "[4/4] physics verifier"
"$py" "$here/verifier/make_cases.py" "$run"
"$py" "$here/verifier/verify.py" "$run/cases.json" "$run/verifier_results.csv" "$cfg" "$SAM3_PATH"
"$py" "$here/verifier/summarize.py" "$run/verifier_results.csv"
