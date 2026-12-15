#!/usr/bin/env bash
# 第二層評估（任意 seed 的第 3 回合）：追蹤 + 偵測多出來的東西。第 1、2 回合固定 seed 0，第 3 回合用 S。
# 用法：bash scripts/track_seed.sh <S> <場景:做法> ...   做法 = direct | L1 | L12
cd "$(dirname "$0")/.."
T=experiments/11_two_turn; P=../goal-force/venv/bin/python; S=$1; shift
for job in "$@"; do
  n=${job%%:*}; v=${job##*:}
  s2=$([ $v = direct ] && echo "" || echo L1); s3=$([ $v = direct ] && echo "" || echo $v)
  out=$T/tracks/${n}_${v}_t3s${S}.npz
  vids="$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0.mp4) $(ls $T/gf_outputs/*_${n}_t2${s2}__*seed_0.mp4) $(ls $T/gf_outputs/*_${n}_t3${s3}__*seed_${S}.mp4)" || continue
  if [ ! -f $out ]; then
    echo "[track_seed] $n $v seed $S $(date +%T)"
    nice $P tools/track_memory.py --objects $T/objects/$n.npz --videos $vids --out $out 2>&1 | grep track_memory
  fi
  nice $P tools/extras_track.py --tracks $out --memory_image "$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0-image_condition.png)" \
     --videos $vids --out_dir $T/tracks/${n}_${v}_t3s${S} 2>&1 | grep extras_track | sed "s/^/$n $v s$S /"
done
echo "[track_seed] done $(date +%T)"
