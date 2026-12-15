import json, math, numpy as np, collections, sys
D = json.load(open('experiments/12_verify/tracks.json')); W, H, E = 832, 480, 6
def feat(r):
    tr = [t for t in r['tr']]; vis = [t for t in tr if t[1] > 0]
    if not vis: return dict(move=0, cos=0, vanish=1, ratio=0, exit=0)
    f, l = vis[0], vis[-1]
    exit_ = int(l[4] <= E or l[5] <= E or l[6] >= W - 1 - E or l[7] >= H - 1 - E)
    gone = tr[-1][1] == 0
    d = np.array([l[2] - f[2], l[3] - f[3]]); mv = float(np.linalg.norm(d))
    u = np.array([math.cos(math.radians(r['angle'])), -math.sin(math.radians(r['angle']))])
    areas = [t[1] for t in vis]
    return dict(move=mv, cos=float(d @ u / mv) if mv > 1 else 0, vanish=int(gone and not exit_), ratio=(np.median(areas[-3:]) / max(np.median(areas[:3]), 1)), exit=exit_)
def passed(f):
    return int(f['move'] >= 40 and f['cos'] >= 0.5 and not f['vanish'] and (f['exit'] or 0.4 <= f['ratio'] <= 2.5))
rows = []
for k, r in D.items():
    n, t, v, s = k.split('|'); f = feat(r); rows.append(dict(scene=n, turn=t, ver=v, seed=s, ok=r['ok'], p=passed(f), **f))
if __name__ == '__main__':
    tp = sum(r['p'] and r['ok'] for r in rows); fp = sum(r['p'] and not r['ok'] for r in rows); fn = sum(not r['p'] and r['ok'] for r in rows); tn = len(rows) - tp - fp - fn
    print(f'pass&ok {tp}  pass&bad {fp}  fail&ok {fn}  fail&bad {tn}  | base rate {(tp+fn)/len(rows):.0%}  precision {tp/max(tp+fp,1):.0%}  recall {tp/max(tp+fn,1):.0%}')
    by = collections.defaultdict(list)
    for r in rows: by[r['scene']].append(r)
    for s, v in by.items():
        print(f"{s:16s} n={len(v):2d} ok={sum(r['ok'] for r in v):2d} pass={sum(r['p'] for r in v):2d} pass&ok={sum(r['p'] and r['ok'] for r in v):2d}")
    if len(sys.argv) > 1:
        for r in rows:
            if r['p'] != r['ok']: print({k: (round(x, 2) if isinstance(x, float) else x) for k, x in r.items()})
