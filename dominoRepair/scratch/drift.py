# usage: drift.py scene t2 t2L1 t3:1 ...   (name:seed, default seed 0) — same metric as README section 7
import sys, glob, numpy as np
sys.path.insert(0,'tools'); from common import read_video
T='experiments/11_two_turn'; n=sys.argv[1]
v0=read_video(glob.glob(f'experiments/10_baseline/gf_outputs/*__{n}__*seed_0.mp4')[0])[0]
vs={}
for k in sys.argv[2:]:
    t,s=(k.split(':')+['0'])[:2]
    g=glob.glob(f'{T}/gf_outputs/*_{n}_{t}__*seed_{s}.mp4')
    if g: vs[k]=read_video(g[0])[0]
st=np.stack([np.asarray(f,np.float32).mean(-1) for x in [v0]+list(vs.values()) for f in list(x)[::8]]).std(0)
m=st<np.percentile(st,50); g0=np.asarray(v0[0],np.float32).mean(-1)
d=lambda f: np.abs(np.asarray(f,np.float32).mean(-1)-g0)[m].mean()
print(n,'turn1',round(d(v0[-1]),2),' | '.join(f"{k}: {d(v[-1]):.2f}" for k,v in vs.items()))
