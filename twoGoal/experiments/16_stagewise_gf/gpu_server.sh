#!/bin/bash
# 16 的 GPU 伺服器（照 15 的 gpu_server.sh，多了 --delay_goal：工作的 csv 有 target_start_frame > 0 時延後目標力）：Goal Force 模型只載入一次，從 queue/ 拿工作（bo.py 一次放一支）。當掉就重新啟動（最多 5 次）。
# 結束：touch queue/STOP。紀錄：logs/server.log
# 用法：setsid nohup bash gpu_server.sh > logs/server_nohup.out 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
Q=$HERE/queue; LOG=$HERE/logs/server.log; mkdir -p "$Q/done" "$HERE/logs"
cd "$GF"; source venv/bin/activate
export VRAM_LIMIT_GB=16 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True PYTHONUNBUFFERED=1
export TMPDIR=$GF/.cache HF_HOME=$GF/.cache/huggingface XDG_CACHE_HOME=$GF/.cache MPLCONFIGDIR=$GF/.cache/mpl
for attempt in 1 2 3 4 5; do
  [ -e "$Q/STOP" ] && break
  echo "===== start $attempt $(date '+%F %T') =====" >> "$LOG"
  python scripts/inference/inference_goal_force.py --device_id 0 --world_size 1 --seeds 0 \
    --control_signal_type goal_force --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
    --job_queue "$Q" --example_paths none --delay_goal >> "$LOG" 2>&1
  echo "===== exit $? $(date '+%F %T') =====" >> "$LOG"
  [ -e "$Q/STOP" ] && break
  sleep 30
done
echo "SERVER DONE $(date '+%F %T')" >> "$LOG"
