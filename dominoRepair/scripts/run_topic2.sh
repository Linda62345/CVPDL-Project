#!/bin/bash
# 子題 2 後處理與評分（Goal Force 第二回合影片已經生成之後）。
#
# 用法：bash dominoRepair/scripts/run_topic2.sh <exp_dir> <turn1.mp4> <turn1_tracks.npz>
#   exp_dir 裡要有：
#     M1.mp4   第二回合（起始圖 = 第一回合原版最後一幀）
#     M3.mp4   第二回合（起始圖 = 第一回合修復後的最後一幀），可選
# 產生：
#     M2.mp4   M1 + 用「第一回合原始起始圖」的外觀參考修復（A 組骨牌固定在倒下姿態）
#     M1_lock.mp4 / M3_lock.mp4   M4：狀態鎖（A 組像素鎖在第二回合第 0 幀）
#   以及每支影片的 *_tracks.npz、*_eval2.json，最後 summary2.md
set -uo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
PY="$REPO/goal-force/venv/bin/python"
TOOLS="$REPO/dominoRepair/tools"
EXP=$(realpath "$1"); T1=$(realpath "$2"); T1TR=$(realpath "$3")
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd "$EXP"

# A 組 = 第一回合倒下的骨牌
A_IDS=$("$PY" -c "
import sys; sys.path.insert(0, '$TOOLS')
from common import load_tracks; from evaluate import per_domino_states, fall_times
m, i = load_tracks('$T1TR'); ft = fall_times(per_domino_states(m, i)['fallen'])
print(' '.join(str(k) for k in range(len(ft)) if ft[k] >= 0))")
echo "[topic2] A ids: $A_IDS"

track() {  # $1 = video name (no .mp4)
  [ -f "$1_tracks.npz" ] || "$PY" "$TOOLS/track.py" --video "$1.mp4" --out "$1_tracks.npz" --init_last "$T1TR"
}
evalv() {
  "$PY" "$TOOLS/twoturn.py" evaluate --video "$1.mp4" --tracks "$1_tracks.npz" --t1_tracks "$T1TR" --out "$1_eval2.json" > /dev/null
}

for v in M1 M3; do
  [ -f "$v.mp4" ] || continue
  track "$v"; evalv "$v"
  # M4：狀態鎖
  if [ ! -f "${v}_lock.mp4" ]; then
    "$PY" "$TOOLS/twoturn.py" state_lock --video "$v.mp4" --tracks "${v}_tracks.npz" --t1_tracks "$T1TR" --out "${v}_lock.mp4"
  fi
  track "${v}_lock"; evalv "${v}_lock"
done

# M2：M1 + 原始外觀參考（第一回合第 0 幀的貼圖），A 組固定在第 0 幀的倒下姿態，VACE pose_hint
if [ -f M1.mp4 ] && [ ! -f M2.mp4 ]; then
  "$PY" "$TOOLS/repair.py" --video M1.mp4 --tracks M1_tracks.npz --method pose_hint --out M2.mp4 \
    --tex_video "$T1" --tex_tracks "$T1TR" --static_ids $A_IDS --save_debug
fi
if [ -f M2.mp4 ]; then track M2; evalv M2; fi

"$PY" - <<EOF
import json, glob, os
cols = [("extra_cream_px", "憑空出現的骨牌色像素↓"), ("A_stay_fallen", "A 維持倒下↑"), ("A_stood_up", "A 站回來↓"), ("A_lost", "A 消失↓"), ("A_moved", "A 自己移動↓"),
        ("A_deform_rate", "A 變形率↓"), ("B_fell", "B 倒下比例↑"), ("B_lost", "B 消失↓"),
        ("pips_turn2_start", "起始點數"), ("pips_turn2_end", "終幀點數")]
rows = ["| 方法 | " + " | ".join(c[1] for c in cols) + " |", "|---" * (len(cols) + 1) + "|"]
for p in sorted(glob.glob("*_eval2.json")):
    d = json.load(open(p)); n = p[:-len("_eval2.json")]
    f = lambda v: f"{v:.3f}" if isinstance(v, float) else str(v)
    rows.append(f"| {n} | " + " | ".join(f(d.get(k)) for k, _ in cols) + " |")
open("summary2.md", "w").write("\n".join(rows) + "\n"); print("\n".join(rows))
EOF
