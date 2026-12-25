#!/usr/bin/env bash
# 第二層：對每個場景的「直接接續」與「第一層」三回合，追蹤記憶物體（CPU，一個場景約 15 分鐘起跳）
cd "$(dirname "$0")/.."
T=experiments/11_two_turn; P=../goal-force/venv/bin/python
for v in "" L1; do
  for n in "$@"; do
    out=$T/tracks/${n}_${v:-direct}.npz
    [ -f $out ] && continue
    vids="$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0.mp4)"
    for t in t2 t3; do f=$(ls $T/gf_outputs/*_${n}_${t}${v}__*seed_0.mp4 2>/dev/null) || continue 2; vids="$vids $f"; done
    echo "[track_all] $n ${v:-direct} $(date +%T)"
    $P tools/track_memory.py --objects $T/objects/$n.npz --videos $vids --out $out 2>&1 | grep track_memory
  done
done
