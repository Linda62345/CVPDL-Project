#!/bin/bash
# 第二輪：資料 12000 → 36000 個場景，訓練更久（world 60000 步、policy 80000 步），再評估。第一輪結果在 results/eval_round1.*
set -u
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../../.." && pwd); PY=$ROOT/goal-force/venv/bin/python
cd "$ROOT"
echo "[$(date '+%F %T')] gen start"
$PY $HERE/gen_data.py --scenes 36000 --workers 14 > $HERE/logs/gen_data_round2.log 2>&1
echo "[$(date '+%F %T')] data ready: $(ls $HERE/data/shard_*.npz | wc -l) shards"
$PY $HERE/train.py --model world --steps 60000 --bs 1024 --threads 6 > $HERE/logs/train_world_round2.log 2>&1 &
P1=$!
$PY $HERE/train.py --model policy --steps 80000 --threads 8 > $HERE/logs/train_policy_round2.log 2>&1 &
P2=$!
wait $P1; echo "[$(date '+%F %T')] world exit=$?"; wait $P2; echo "[$(date '+%F %T')] policy exit=$?"
$PY $HERE/evaluate.py > $HERE/logs/evaluate_round2.log 2>&1; echo "[$(date '+%F %T')] evaluate exit=$?"
echo "ROUND2 DONE"
