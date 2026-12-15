#!/usr/bin/env bash
# 新場景第 2 回合：從原版基準第 1 回合（seed 0）最後一幀產生起始圖（直接接續 = 最後一幀；第一層 = memory.py），寫 CSV。
# 用法：bash scripts/make_t2.sh <場景> <角度> <x> <y> "<caption>"   （兩個版本用同一個指令；不排佇列）
set -e
cd "$(dirname "$0")/.."
T=experiments/11_two_turn; I=$T/inputs; P=../goal-force/venv/bin/python
n=$1; ang=$2; x=$3; y=$4; cap=$5
H="image,projectile_force_angle,projectile_force_magnitude,projectile_coordx,projectile_coordy,projectile_mass,target_indirect_force_angle,target_indirect_force_magnitude,target_coordx,target_coordy,target_mass,width,height,caption"
orig="$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0-image_condition.png)"; v1="$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0.mp4)"
$P -c "import sys;sys.path.insert(0,'tools');from common import read_video;import cv2,numpy as np;f=np.asarray(read_video('$v1')[0][-1]);cv2.imwrite('$I/images/${n}_t2.png',cv2.cvtColor(f,cv2.COLOR_RGB2BGR))" 2>&1 | grep -v Warn || true
$P tools/memory.py step --memory "$orig" --video "$v1" --out $I/images/${n}_t2L1.png --dirty_out $T/mem/${n}_dirty1.png 2>&1 | grep -v Warn || true
for t in t2 t2L1; do
  printf '%s\n%s.png,-1.0,-1.0,%s,%s,-1,%s,350.0,%s,%s,-1,832,480,"%s"\n' "$H" "${n}_$t" $x $y $ang $x $y "$cap" > $I/${n}_$t.csv
done
echo "[make_t2] $n ready $(date +%T)"
