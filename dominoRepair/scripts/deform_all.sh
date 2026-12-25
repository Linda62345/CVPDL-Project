#!/usr/bin/env bash
# 第三層原型 B：每個場景 × 做法跑逐幀外觀跳動偵測
cd "$(dirname "$0")/.."
T=experiments/11_two_turn; P=../goal-force/venv/bin/python
for n in paw_tool1 ballthendominos tennis cantaloupes; do for v in direct L1; do
  sfx=$([ $v = L1 ] && echo L1)
  echo "== $n $v"
  nice $P tools/deform_temporal.py --tracks $T/tracks/${n}_${v}.npz --videos $(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0.mp4) \
    $(ls $T/gf_outputs/*_${n}_t2${sfx}__*seed_0.mp4) $(ls $T/gf_outputs/*_${n}_t3${sfx}__*seed_0.mp4) --out_dir $T/deform/${n}_${v} 2>&1 | grep -E 'temporal|Error' | head -6
done; done
