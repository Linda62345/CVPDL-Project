#!/usr/bin/env bash
# 接下一回合：從 <上一回合影片> 產生起始圖，寫 CSV（座標用影像座標 y 往下，這裡轉成 Goal Force 的 y 往上），插到 GPU 佇列最前面。
# 用法：bash scripts/chain_next.sh <場景> <模式 direct|L1|clean> <上一回合標籤> <新標籤> <角度> <x> <y影像> "<caption>" [seed] [上一回合seed]
#   L1 / clean 會讀寫 mem/<場景>_<模式>dirty_<標籤>.png（上一回合的不存在就當第一次）
set -e
cd "$(dirname "$0")/.."
D=$PWD; T=experiments/11_two_turn; I=$T/inputs; P=../goal-force/venv/bin/python; Q=experiments/10_baseline/queue.txt
n=$1; mode=$2; prev=$3; new=$4; ang=$5; x=$6; yimg=$7; cap=$8; seed=${9:-0}; pseed=${10:-0}
if [ "$prev" = t1 ]; then v=$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0.mp4 | head -1); else v=$(ls $T/gf_outputs/*_${n}_${prev}__*seed_${pseed}.mp4); fi
orig="$(ls experiments/10_baseline/gf_outputs/*__${n}__*seed_0-image_condition.png)"
pd=$T/mem/${n}_${mode}dirty_${prev}.png; nd=$T/mem/${n}_${mode}dirty_${new}.png
case $mode in
  direct) $P -c "import sys;sys.path.insert(0,'tools');from common import read_video;import cv2,numpy as np;f=np.asarray(read_video('$v')[0][-1]);cv2.imwrite('$I/images/${n}_${new}.png',cv2.cvtColor(f,cv2.COLOR_RGB2BGR))" 2>&1 | grep -v Warn || true ;;
  L1)     $P tools/memory.py step --memory "$orig" --video "$v" $([ -f $pd ] && echo --dirty $pd) --out $I/images/${n}_${new}.png --dirty_out $nd 2>&1 | grep memory ;;
  clean)  $P tools/memory.py step --clean --memory "$orig" --video "$v" $([ -f $pd ] && echo --dirty $pd) --out $I/images/${n}_${new}.png --dirty_out $nd 2>&1 | grep memory ;;
esac
y=$((480 - yimg))
H="image,projectile_force_angle,projectile_force_magnitude,projectile_coordx,projectile_coordy,projectile_mass,target_indirect_force_angle,target_indirect_force_magnitude,target_coordx,target_coordy,target_mass,width,height,caption"
printf '%s\n%s.png,-1.0,-1.0,%s,%s,-1,%s,350.0,%s,%s,-1,832,480,"%s"\n' "$H" "${n}_$new" $x $y $ang $x $y "$cap" > $I/${n}_$new.csv
line="cd $D && bash scripts/run_goalforce.sh $T/gf_outputs '$seed' $D/$I/${n}_$new.csv >> $T/gf.log 2>&1"
tmp=$(mktemp); { echo "$line"; cat $Q; } > $tmp; cp $tmp $Q; rm $tmp
$P -c "
import cv2
im=cv2.imread('$I/images/${n}_${new}.png'); cv2.circle(im,($x,$yimg),14,(255,0,255),3); cv2.imwrite('$T/inputs/images/_check_${n}_${new}.jpg',im)"
echo "[chain] $n $new queued (seed $seed), check image: $T/inputs/images/_check_${n}_${new}.jpg"
