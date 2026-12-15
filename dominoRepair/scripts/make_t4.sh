#!/usr/bin/env bash
# 第 4 回合：從第 3 回合（seed 0）最後一幀產生起始圖（直接接續 = 最後一幀；第一層 = memory.py，接續 dirty2），寫 CSV，排到 GPU 佇列最後。
# 用法：bash scripts/make_t4.sh <場景> <角度> <x> <y> "<caption>"   （兩個版本用同一個指令）
set -e
cd "$(dirname "$0")/.."
D=$PWD; T=experiments/11_two_turn; I=$T/inputs; P=../goal-force/venv/bin/python
n=$1; ang=$2; x=$3; y=$4; cap=$5
H="image,projectile_force_angle,projectile_force_magnitude,projectile_coordx,projectile_coordy,projectile_mass,target_indirect_force_angle,target_indirect_force_magnitude,target_coordx,target_coordy,target_mass,width,height,caption"
v3=$(ls $T/gf_outputs/*_${n}_t3__*seed_0.mp4); v3L=$(ls $T/gf_outputs/*_${n}_t3L1__*seed_0.mp4)
$P -c "import sys;sys.path.insert(0,'tools');from common import read_video;import cv2,numpy as np;f=np.asarray(read_video('$v3')[0][-1]);cv2.imwrite('$I/images/${n}_t4.png',cv2.cvtColor(f,cv2.COLOR_RGB2BGR))" 2>&1 | grep -v Warn || true
$P tools/memory.py step --memory "$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0-image_condition.png)" --video "$v3L" \
   --dirty $T/mem/${n}_dirty2.png --out $I/images/${n}_t4L1.png --dirty_out $T/mem/${n}_dirty3.png 2>&1 | grep -v Warn || true
for t in t4 t4L1; do
  printf '%s\n%s.png,-1.0,-1.0,%s,%s,-1,%s,350.0,%s,%s,-1,832,480,"%s"\n' "$H" "${n}_$t" $x $y $ang $x $y "$cap" > $I/${n}_$t.csv
  echo "cd $D && bash scripts/run_goalforce.sh $T/gf_outputs '0' $D/$I/${n}_$t.csv >> $T/gf.log 2>&1" >> experiments/10_baseline/queue.txt
done
echo "[make_t4] $n queued $(date +%T)"
