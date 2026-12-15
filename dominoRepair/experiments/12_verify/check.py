"""check.py <video> <x> <y影像> <角度>  → 用 SAM2 追蹤施力點上的物體，印出是否通過驗證。"""
import sys, json, math, numpy as np
sys.argv, args = sys.argv[:1] + ['cuda'], sys.argv[1:]
import importlib.util, types
src = open('experiments/12_verify/track_target.py').read().split("for r in csv.DictReader")[0]
g = {}; exec(compile(src, 'tt', 'exec'), g)
tr = g['track'](args[0], float(args[1]), float(args[2]))
sys.path.insert(0, 'experiments/12_verify')
r = dict(tr=tr, angle=float(args[3]))
W, H, E = 832, 480, 6
vis = [t for t in tr if t[1] > 0]; f, l = vis[0], vis[-1]
exit_ = int(l[4] <= E or l[5] <= E or l[6] >= W - 1 - E or l[7] >= H - 1 - E); gone = tr[-1][1] == 0
d = np.array([l[2] - f[2], l[3] - f[3]]); mv = float(np.linalg.norm(d)); u = np.array([math.cos(math.radians(r['angle'])), -math.sin(math.radians(r['angle']))])
cos = float(d @ u / mv) if mv > 1 else 0; ratio = np.median([t[1] for t in vis[-3:]]) / max(np.median([t[1] for t in vis[:3]]), 1)
ok = mv >= 40 and cos >= 0.5 and not (gone and not exit_) and (exit_ or 0.4 <= ratio <= 2.5)
print(f"VERIFY {'PASS' if ok else 'FAIL'} move={mv:.0f}px cos={cos:.2f} area0={f[1]} ratio={ratio:.2f} exit={exit_} vanished={int(gone and not exit_)}")
