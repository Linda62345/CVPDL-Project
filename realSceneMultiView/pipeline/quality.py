"""Angle x scene quality table and failure attribution (one rule for every view).
For each view: canvas black %, generated %, fill seed, fill/video/physics results, and failure categories:
  fill:new-person      SAM 3 'person' mask in the generated region that has < person_outside_px outside it
  fill:person-continued  person mask in the generated region that continues a person already in the rendered photo
  fill:extra-ball      unmatched ball detection > 50% inside the generated region
  geometry:ball        a planned ball not found / extra detection outside the generated region / track errors
  physics              physics checks (view independent)
Writes quality_table.csv (long) and quality_matrix.md (angle x scene)."""
import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from transformers import Sam3Model, Sam3Processor

root, cfg_path, sam = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
cfg = json.loads(cfg_path.read_text())
model = Sam3Model.from_pretrained(str(sam), dtype=torch.float32).cuda().eval()
processor = Sam3Processor.from_pretrained(str(sam))
rows = []
for vd in sorted(root.glob('*_*/view_*')):
    if not (vd / 'check.json').exists(): continue
    v = json.loads((vd / 'view.json').read_text()); fj = json.loads((vd / 'fill.json').read_text())
    ck = json.loads((vd / 'check.json').read_text()); ph = json.loads((vd.parent / 'physics.json').read_text())['checks']
    hole = np.asarray(Image.open(vd / 'filled_mask.png')) > 0
    cats = []
    if any('person' in r for r in fj['reasons']):
        img = Image.open(vd / 'filled.png').convert('RGB')
        tok = processor(images=img, text='person', return_tensors='pt').to(model.device)
        with torch.inference_mode(): pred = model(**tok)
        found = processor.post_process_instance_segmentation(pred, threshold=cfg['check_confidence'], mask_threshold=cfg['mask_threshold'],
                                                             target_sizes=tok.original_sizes.tolist())[0]
        for m in found['masks'].cpu().numpy().astype(bool):
            if (m & hole).sum() <= cfg['gf_person_overlap_px']: continue
            cats.append('fill:person-continued' if (m & ~hole).sum() >= cfg['person_outside_px'] else 'fill:new-person')
    if any('generated region' in r and 'ball' in r for r in fj['reasons']): cats.append('fill:extra-ball')
    vr = ck['reasons']
    if vr:
        only_extra = all('balls, expected' in r for r in vr)
        if not (only_extra and any('ball' in r and 'generated' in r for r in fj['reasons'])): cats.append('geometry:ball')
        elif 'fill:extra-ball' not in cats: cats.append('fill:extra-ball')
    if [r for r in fj['reasons'] if 'extra ball' in r and 'generated' not in r] and 'geometry:ball' not in cats: cats.append('geometry:ball')
    if ph['result'] != 'pass': cats.append('physics')
    absent = []
    for lab_ in cfg.get('check_absent_labels', []):
        img = Image.open(vd / 'filled.png').convert('RGB')
        tok = processor(images=img, text=cfg['prompts'][lab_], return_tensors='pt').to(model.device)
        with torch.inference_mode(): pred = model(**tok)
        found = processor.post_process_instance_segmentation(pred, threshold=cfg['check_confidence'], mask_threshold=cfg['mask_threshold'],
                                                             target_sizes=tok.original_sizes.tolist())[0]
        big = [int(m.sum()) for m in found['masks'].cpu().numpy().astype(bool) if m.sum() > cfg['gf_person_overlap_px']]
        if big: absent.append(f'{lab_} x{len(big)}')
    if absent: cats.append('removed-object-visible')
    gen_pct = 100 * fj.get('filled_fraction', v['hole_fraction'])
    if gen_pct > cfg.get('view_max_generated_percent', 101): cats.append('out-of-range')
    ok = fj['result'] == 'pass' and ck['result'] == 'pass' and ph['result'] == 'pass' and not absent
    rows.append(dict(scene=vd.parent.name, angle=int(round(v['angle'])), canvas_black_percent=round(100 * v['canvas_hole_fraction'], 2),
                     generated_percent=round(gen_pct, 2), kept_black_percent=round(100 * fj.get('kept_black_fraction', 0), 2),
                     removed_objects_seen='; '.join(absent), fill_seed=fj['seed'], fill_check=fj['result'],
                     video_check=ck['result'], physics=ph['result'], overall='pass' if ok else 'fail', categories='; '.join(dict.fromkeys(cats)),
                     fill_reasons='; '.join(fj['reasons'])[:200], video_reasons='; '.join(vr)[:200], flags='; '.join(v['flags'])))
    print(rows[-1]['scene'], rows[-1]['angle'], rows[-1]['overall'], rows[-1]['categories'], flush=True)
with open(root / 'quality_table.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
angles = sorted({r['angle'] for r in rows}); scenes = sorted({r['scene'] for r in rows})
get = {(r['scene'], r['angle']): r for r in rows}
lines = ['| 景 | ' + ' | '.join(f'{a:+d}°' for a in angles) + ' |', '|---|' + '---|' * len(angles)]
for s in scenes:
    cells = []
    for a in angles:
        r = get.get((s, a))
        cells.append('—' if r is None else f"{'✓' if r['overall'] == 'pass' else '✗'} 黑{r['canvas_black_percent']:.0f}/生{r['generated_percent']:.0f}")
    lines.append(f'| {s[-2:]} | ' + ' | '.join(cells) + ' |')
lines.append('| 通過 | ' + ' | '.join(f"{sum(get[(s, a)]['overall'] == 'pass' for s in scenes if (s, a) in get)}/{sum((s, a) in get for s in scenes)}" for a in angles) + ' |')
(root / 'quality_matrix.md').write_text('\n'.join(lines) + '\n')
print('\n'.join(lines))
