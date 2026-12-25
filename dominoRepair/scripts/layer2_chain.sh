#!/usr/bin/env bash
# 第一＋二層（L12）：等第一層版的三回合追蹤（tracks/<n>_L1.npz）出來 → 找每回合的清單外東西 →
#   第 1 回合結束沒有多出東西時，L12 的第 2 回合輸入和 L1 完全相同（影片可直接沿用），
#   所以只需要產生 L12 的第 3 回合起始圖並排上 GPU。第 1 回合就有多出東西的場景先記下來，不排。
cd "$(dirname "$0")/.."
D=$PWD; T=experiments/11_two_turn; I=$T/inputs; P=../goal-force/venv/bin/python
for n in "$@"; do
  until [ -f $T/tracks/${n}_L1.npz ]; do sleep 60; done
  orig="$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0-image_condition.png)"
  v1="$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0.mp4)"
  v2="$(ls $T/gf_outputs/*_${n}_t2L1__*seed_0.mp4)"; v3="$(ls $T/gf_outputs/*_${n}_t3L1__*seed_0.mp4)"
  $P tools/extras_track.py --tracks $T/tracks/${n}_L1.npz --memory_image "$orig" --videos $v1 $v2 $v3 --out_dir $T/tracks/${n}_L1 2>&1 | grep extras_track
  k1=$($P -c "import numpy as np;print(len(np.load('$T/tracks/${n}_L1/turn1_extras.npz')['masks']))")
  if [ "$k1" != "0" ]; then echo "[L12] $n: turn 1 already has $k1 extras -> needs its own turn 2, not queued"; continue; fi
  r=$($P tools/memory.py step --memory "$orig" --video $v2 --dirty $T/mem/${n}_dirty1.png \
     --extras $T/tracks/${n}_L1/turn2_extras.npz --tracks $T/tracks/${n}_L1.npz \
     --out $I/images/${n}_t3L12.png --dirty_out $T/mem/${n}_dirty2_L12.png); echo "$r"
  if echo "$r" | grep -q "removed 0 px"; then echo "[L12] $n: nothing to remove -> L12 turn 3 = L1 turn 3, not queued"; continue; fi
  sed "s/${n}_t3.png/${n}_t3L12.png/" $I/${n}_t3.csv > $I/${n}_t3L12.csv
  # 排在佇列裡最後一個多回合實驗（11_two_turn）後面、原版基準的前面
  Q=experiments/10_baseline/queue.txt; line="cd $D && bash scripts/run_goalforce.sh $T/gf_outputs '0' $D/$I/${n}_t3L12.csv >> $T/gf.log 2>&1"
  k=$(grep -n "11_two_turn" $Q | tail -1 | cut -d: -f1); k=${k:-0}
  { head -n $k $Q; echo "$line"; tail -n +$((k+1)) $Q; } > $Q.tmp && mv $Q.tmp $Q
  echo "[L12] $n: queued turn 3 at $(date +%T)"
done
