import csv, glob, sys, json
sys.path.insert(0, 'tools'); from verify import verify; from common import read_video
T = 'experiments/11_two_turn'; out = []
for r in csv.DictReader(open(f'{T}/judge.csv')):
    for v, key in (('', 'direct_ok'), ('L1', 'L1_ok')):
        n, t, s = r['scene'], 't' + r['turn'], r['seed']
        c = list(csv.DictReader(open(f'{T}/inputs/{n}_{t}{v}.csv')))[0]
        g = glob.glob(f'{T}/gf_outputs/*_{n}_{t}{v}__*seed_{s}.mp4')
        if not g: continue
        m = verify(read_video(g[0])[0], float(c['target_coordx']), float(c['target_coordy']), float(c['target_indirect_force_angle']))
        out.append(dict(scene=n, turn=t, ver=v or 'direct', seed=s, ok=int(r[key]), **{k: round(x, 3) for k, x in m.items()}))
        print(out[-1], flush=True)
json.dump(out, open('experiments/12_verify/scores.json', 'w'), ensure_ascii=False, indent=0)
