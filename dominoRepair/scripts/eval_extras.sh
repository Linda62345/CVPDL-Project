#!/usr/bin/env bash
# 用同一套（最新的）偵測規則，重跑所有已追蹤好的「場景 × 做法」，輸出每回合多出來的東西數量
cd "$(dirname "$0")/.."
T=experiments/11_two_turn; P=../goal-force/venv/bin/python
for v in direct L1; do for n in ballthendominos tennis cantaloupes paw_tool1; do
  [ -f $T/tracks/${n}_${v}.npz ] || continue
  sfx=$([ $v = L1 ] && echo L1 || echo "")
  vids="$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0.mp4) $(ls $T/gf_outputs/*_${n}_t2${sfx}__*seed_0.mp4) $(ls $T/gf_outputs/*_${n}_t3${sfx}__*seed_0.mp4)"
  nice $P tools/extras_track.py --tracks $T/tracks/${n}_${v}.npz --memory_image "$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0-image_condition.png)" \
     --videos $vids --out_dir $T/tracks/${n}_${v} 2>&1 | grep extras_track | sed "s/^/$n $v /"
done; done
