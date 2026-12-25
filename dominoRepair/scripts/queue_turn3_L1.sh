#!/usr/bin/env bash
# 等第一層記憶的第二回合全部跑完 → 用 memory.py 產生第三回合起始圖 → 第三回合（指令和直接接續版相同）排到佇列最前面
set -e
cd "$(dirname "$0")/.."
D=$PWD; T=experiments/11_two_turn; I=$T/inputs; P=../goal-force/venv/bin/python
until [ "$(ls $T/gf_outputs/*_t2L1__*seed_0.mp4 2>/dev/null | wc -l)" -ge 4 ]; do sleep 60; done
sleep 30
: > $T/queue_t3L1.txt
for n in ballthendominos tennis cantaloupes paw_tool1; do
  $P tools/memory.py step --memory "$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0-image_condition.png)" \
     --video "$(ls $T/gf_outputs/*_${n}_t2L1__*seed_0.mp4)" --dirty $T/mem/${n}_dirty1.png \
     --out $I/images/${n}_t3L1.png --dirty_out $T/mem/${n}_dirty2.png
  sed "s/${n}_t3.png/${n}_t3L1.png/" $I/${n}_t3.csv > $I/${n}_t3L1.csv
  echo "cd $D && bash scripts/run_goalforce.sh $T/gf_outputs '0' $D/$I/${n}_t3L1.csv >> $T/gf.log 2>&1" >> $T/queue_t3L1.txt
done
Q=experiments/10_baseline/queue.txt
cat $T/queue_t3L1.txt $Q > $Q.tmp && mv $Q.tmp $Q
echo "[turn3 L1] queued $(date +%T)"
