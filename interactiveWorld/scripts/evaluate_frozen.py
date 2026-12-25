"""V20 frozen evaluation: freeze the method, then score one pipeline run against a manifest.

    # 1. before seeing any test photo: record the method version
    python3 scripts/evaluate_frozen.py freeze --out runtime/eval_<date>/freeze.json
    # 2. run the pipeline once (no edits in between), e.g.
    python3 scripts/run_photo_pipeline.py --images <test photos> --out runtime/eval_<date>/run
    # 3. score; refuses if the code changed since step 1
    python3 scripts/evaluate_frozen.py score --freeze runtime/eval_<date>/freeze.json \
        --manifest eval_manifest.json --run runtime/eval_<date>/run --out runtime/eval_<date>/metrics.json

Manifest (written before the run, never edited after):
    {"images": [{"name": "img01", "category": "billiards",
                 "expected_dynamic": 3,            # objects a person counts as movable (optional)
                 "standard_diameter_m": 0.0572,    # regulation size of the balls (optional)
                 "split": "unseen"}]}
Annotations are only read here, never by the method. See docs/EVAL_PROTOCOL_V20.md.
"""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
FROZEN=['compiler/*.py','scripts/photo_to_world.py','scripts/perceive_interactive_roles.py','viewer/*.mjs']


def code_hash():
    files=sorted({p for g in FROZEN for p in ROOT.glob(g) if p.is_file() and not p.name.startswith('test_')})
    h=hashlib.sha256()
    for p in files:h.update(str(p.relative_to(ROOT)).encode());h.update(p.read_bytes())
    return h.hexdigest(),[str(p.relative_to(ROOT)) for p in files]


def freeze(a):
    if a.out.exists():sys.exit(f'{a.out} exists; freezes are never overwritten')
    digest,files=code_hash()
    git=lambda *c:subprocess.run(['git',*c],cwd=ROOT,capture_output=True,text=True).stdout.strip()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(dict(code_sha256=digest,files=files,git_head=git('rev-parse','HEAD'),git_dirty=bool(git('status','--porcelain','--',*FROZEN)),note=a.note),indent=1))
    print('frozen',digest[:12],len(files),'files')


def diameters(world):
    return [2*o['radius'] for o in world['objects'] if o.get('shape')=='sphere' and o.get('radius')]


def score(a):
    fz=json.loads(a.freeze.read_text());digest,_=code_hash()
    if digest!=fz['code_sha256'] and not a.allow_changed:sys.exit('method code changed since freeze; results would not be a frozen evaluation (use --allow-changed only for a labelled development run)')
    man=json.loads(a.manifest.read_text());rows=[]
    for e in man['images']:
        n=e['name'];final=a.run/'worlds'/f'{n}_v19'/'world.json';raw=a.run/'worlds'/n/'world.json';chk=a.run/'checks'/f'{n}_v19.json'
        r=dict(name=n,category=e.get('category'),split=e.get('split'),built=final.exists())
        if r['built']:
            w=json.loads(final.read_text());w0=json.loads(raw.read_text()) if raw.exists() else w
            dyn=[o for o in w['objects'] if o.get('mass',0)>0]
            r.update(dynamic=len(dyn),interaction_pass=bool(json.loads(chk.read_text()).get('functional_pass')) if chk.exists() else False,
                     metric_scale=w0.get('metric_scale',{}).get('status'))
            if e.get('expected_dynamic') is not None:r.update(expected_dynamic=e['expected_dynamic'],count_abs_error=abs(len(dyn)-e['expected_dynamic']),count_exact=len(dyn)==e['expected_dynamic'])
            d0=diameters(w0)
            if len(d0)>=2:r['size_cv_before_refine']=float(np.std(d0)/np.mean(d0))
            if e.get('standard_diameter_m') and diameters(w):
                r['size_rel_error']=float(abs(np.median(diameters(w))/e['standard_diameter_m']-1))
        else:r.update(interaction_pass=False)
        rows.append(r)
    def agg(rs):
        out=dict(images=len(rs),built_rate=np.mean([r['built'] for r in rs]),interaction_pass_rate=np.mean([r['interaction_pass'] for r in rs]))
        c=[r for r in rs if 'count_exact' in r]
        if c:out.update(count_exact_rate=np.mean([r['count_exact'] for r in c]),count_mean_abs_error=np.mean([r['count_abs_error'] for r in c]),count_images=len(c))
        s=[r['size_rel_error'] for r in rs if 'size_rel_error' in r]
        if s:out.update(size_rel_error_median=float(np.median(s)),size_images=len(s))
        v=[r['size_cv_before_refine'] for r in rs if 'size_cv_before_refine' in r]
        if v:out.update(size_cv_median=float(np.median(v)))
        return {k:(float(x) if isinstance(x,(np.floating,np.bool_)) else x) for k,x in out.items()}
    cats=sorted({r['category'] for r in rows})
    res=dict(freeze=fz['code_sha256'],code_matches_freeze=digest==fz['code_sha256'],manifest=str(a.manifest),run=str(a.run),
             overall=agg(rows),by_category={c:agg([r for r in rows if r['category']==c]) for c in cats},images=rows)
    a.out.write_text(json.dumps(res,indent=1,ensure_ascii=False))
    print(json.dumps(res['overall'],indent=1))
    for c,v in res['by_category'].items():print(f"{c:14} n={v['images']} built={v['built_rate']:.2f} pass={v['interaction_pass_rate']:.2f}",
        f"count_exact={v['count_exact_rate']:.2f}" if 'count_exact_rate' in v else '',f"size_err={v['size_rel_error_median']:.3f}" if 'size_rel_error_median' in v else '')


if __name__=='__main__':
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    f=sub.add_parser('freeze');f.add_argument('--out',type=Path,required=True);f.add_argument('--note',default='')
    s=sub.add_parser('score');s.add_argument('--freeze',type=Path,required=True);s.add_argument('--manifest',type=Path,required=True);s.add_argument('--run',type=Path,required=True);s.add_argument('--out',type=Path,required=True);s.add_argument('--allow-changed',action='store_true')
    a=p.parse_args();freeze(a) if a.cmd=='freeze' else score(a)
