"""Recompute the ViewForce tables of the report from the verifier CSV (CPU only, standard library).
Usage: python verifier/summarize.py [verifier_results.csv]     default: results/verifier_results.csv plus the ablation tables"""
import csv, sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
read = lambda p: list(csv.DictReader(open(p)))
CHECKS = [('ball count consistent', 'pass_count'), ('struck ball tracked', 'pass_track'), ('no cushion pass-through', 'pass_cushion_deep'),
          ('other balls still', 'pass_still'), ('no self-acceleration', 'pass_speed')]


def passed(r):
    return all(r[k] == '1' for _, k in CHECKS if k != 'pass_cushion_deep') and (r['reached_cushion'] != '1' or r['pass_cushion_deep'] == '1')


def ratio(rows, key):
    judged = [r for r in rows if r[key] != '']
    return f"{sum(r[key] == '1' for r in judged)}/{len(judged)}"


path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'results/verifier_results.csv'
rows = read(path)
print('Physical validity, +12 degree view, seed 0')
for m in dict.fromkeys(r['method'] for r in rows):
    s = [r for r in rows if r['method'] == m and r['view'] == '+12' and r['seed'] == '0']
    if s: print(f'  {m:20s} ALL PASSED {sum(map(passed, s))}/{len(s)}   ' + '  '.join(f'{n} {ratio(s, k)}' for n, k in CHECKS))
multi = [m for m in dict.fromkeys(r['method'] for r in rows) if m.startswith('GoalForce')]
seeds = {r['scene'] for r in rows if r['method'].startswith('GoalForce') and r['seed'] == '2'}
if seeds:
    print(f'Best of seeds 0-2 on {len(seeds)} scenes')
    for m in multi: print(f'  {m:20s} {sum(any(passed(r) for r in rows if r["method"] == m and r["scene"] == s) for s in seeds)}/{len(seeds)}')
print('Multi-view, ViewForce')
ours = [r for r in rows if r['method'] == 'ViewForce']
area = {}
if len(sys.argv) < 2:
    for q in read(ROOT / 'results/multiview_quality.csv'): area.setdefault(int(float(q['angle'])), []).append(float(q['generated_percent']))
for v in sorted({r['view'] for r in ours}, key=int):
    s = [r for r in ours if r['view'] == v]
    print(f'  {v:>4s} deg  {sum(map(passed, s))}/{len(s)}' + (f'   median inpainted area {median(area[int(v)]):.0f}%' if area else ''))
print(f'  total     {sum(map(passed, ours))}/{len(ours)}')
if len(sys.argv) < 2:
    print('Ablation, 8 scenes x (+12, -24) degrees, in-pipeline acceptance')
    for p in sorted((ROOT / 'results/ablation').glob('*.csv')):
        s = [r for r in read(p) if int(float(r['angle'])) in (12, -24)]
        print(f"  {p.stem:12s} {sum(r['overall'] == 'pass' for r in s)}/{len(s)}")
