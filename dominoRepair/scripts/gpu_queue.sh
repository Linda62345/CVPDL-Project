#!/bin/bash
# 簡單的 GPU 工作佇列：GPU 空了就執行 <queue 檔> 的第一行並把它移除。佇列空了也繼續等（可以隨時加新行）。
# 用法：nohup bash dominoRepair/scripts/gpu_queue.sh <queue.txt> > queue.log 2>&1 &
Q=$1
while true; do
  if ! pgrep -f "inference_goal_force.py|tools/track.py|tools/fix.py" > /dev/null && [ -s "$Q" ]; then
    cmd=$(head -1 "$Q"); sed -i 1d "$Q"
    echo "[queue $(date +%T)] $cmd"; bash -c "$cmd"; echo "[queue $(date +%T)] exit $?"
  fi
  sleep 20
done
