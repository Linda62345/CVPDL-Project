import sys, numpy as np, cv2
sys.path.insert(0, 'tools')
from common import read_video, load_tracks
from evaluate import per_domino_states, fall_times, rest_bad, geom
for scene in ['domino_push', 'ball_push']:
    d = f'experiments/01_official_repair/{scene}'
    fr, _ = read_video(f'{d}/orig.mp4'); m, init = load_tracks(f'{d}/orig_tracks.npz')
    T = min(len(fr), m.shape[0]); m = m[:T]
    st = per_domino_states(m, init); ft = fall_times(st['fallen']); rb = rest_bad(st, T)
    print(scene, 'flagged', np.nonzero(rb)[0].tolist())
    g = [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32) for f in fr[:T]]
    for i in range(m.shape[1]):
        s = st['settle'][i]
        if s < 0: continue
        reg = cv2.dilate(m[s, i].astype(np.uint8), np.ones((5,5),np.uint8)) > 0
        diffs = [np.abs(g[t][reg] - g[s][reg]).mean() for t in range(s, T)]
        g0 = geom(init[i]); gs = geom(m[s, i])
        print(f'  id{i:2d} fall{ft[i]:3d} settle{s:3d} flag={int(rb[i])} pixdiff_max={max(diffs):5.1f} end={diffs[-1]:5.1f} '
              f'settled h/h0={gs["h"]/g0["h"]:.2f} w/h0={gs["w"]/g0["h"]:.2f} area/a0={gs["area"]/g0["area"]:.2f}')
