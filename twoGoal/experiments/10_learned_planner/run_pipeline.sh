#!/bin/bash
# 資料產生（gen_data.py，已在背景）→ 同時訓練 world、policy（各 6 個 CPU 執行緒）→ evaluate.py。只用 CPU。
# 用法：setsid nohup bash run_pipeline.sh > logs/pipeline.out 2>&1 < /dev/null &
set -u
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../../.." && pwd); PY=$ROOT/goal-force/venv/bin/python
cd "$ROOT"
while pgrep -f "10_learned_planner/gen_data.py" >/dev/null; do sleep 60; done
echo "[$(date '+%F %T')] data ready: $(ls $HERE/data/shard_*.npz | wc -l) shards"
$PY $HERE/train.py --model world --steps 20000 --bs 512 --threads 6 > $HERE/logs/train_world.log 2>&1 &
P1=$!
$PY $HERE/train.py --model policy --steps 30000 --threads 6 > $HERE/logs/train_policy.log 2>&1 &
P2=$!
wait $P1; echo "[$(date '+%F %T')] world exit=$?"; wait $P2; echo "[$(date '+%F %T')] policy exit=$?"
$PY $HERE/evaluate.py > $HERE/logs/evaluate.log 2>&1; echo "[$(date '+%F %T')] evaluate exit=$?"
echo "PIPELINE DONE"
