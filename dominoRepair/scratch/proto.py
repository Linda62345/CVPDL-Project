import sys, numpy as np, cv2
sys.path.insert(0,'/home/yoyo/Desktop/Albert/cv_Final/CVPDL-Project/dominoRepair/tools')
from common import read_video, load_tracks
S='/tmp/claude-1000/-home-yoyo-Desktop-Albert-cv-Final/610662ff-3791-4e43-9466-87a1d4849cfa/scratchpad/'
_, init = load_tracks('experiments/01_official_repair/domino_push/orig_tracks.npz')
def analyse(name, path):
    V = np.asarray(read_video(path)[0]); T,H,W,_ = V.shape
    ref = V[1].astype(np.int16)     # frame 0 of the gallery video has an arrow drawn on it
    # first-change time per pixel (sustained 3 frames)
    ch = np.abs(V.astype(np.int16) - ref).max(-1) > 30
    sus = ch[:-2] & ch[1:-1] & ch[2:]
    tc = np.where(sus.any(0), sus.argmax(0), -1)
    # colour model of the objects from frame-0 masks (Lab), chain region C
    lab = cv2.cvtColor(V[1], cv2.COLOR_RGB2LAB).astype(np.float32)
    px = lab[init.any(0)]
    mu, cov = np.median(px,0), np.cov(px.T)
    d = lab - mu; md = np.sqrt(np.einsum('hwi,ij,hwj->hw', d, np.linalg.inv(cov), d))
    like = (md < 2.5).astype(np.uint8)
    like = cv2.morphologyEx(like, cv2.MORPH_CLOSE, np.ones((7,7),np.uint8))
    n, lab_cc = cv2.connectedComponents(like)
    keep = np.unique(lab_cc[init.any(0)]); keep = keep[keep>0]
    C = np.isin(lab_cc, keep)
    U = C & (tc < 0); U = cv2.morphologyEx(U.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5,5),np.uint8)) > 0
    Fz = C & (tc >= 0)
    ts = tc[Fz]; t_last = int(np.percentile(ts, 97))
    front = Fz & (tc >= t_last-3) & (tc <= t_last)
    ys,xs = np.nonzero(front); ps = (xs.mean(), ys.mean())
    # motion energy in chain region per frame
    g = V.astype(np.int16)
    en = [np.abs(g[t]-g[t-1]).max(-1)[cv2.dilate(C.astype(np.uint8),np.ones((25,25),np.uint8))>0].mean() for t in range(1,T)]
    print(name, 'T',T,'C',C.sum(),'U',U.sum(),'fallen',Fz.sum(),'t_last',t_last,'stall pt',np.round(ps),)
    print('  motion', ' '.join(f'{e:.1f}' for e in en[::3]))
    vis = cv2.cvtColor(V[1].copy(), cv2.COLOR_RGB2BGR)
    vis[U] = (0.5*vis[U] + 0.5*np.array([0,255,0])).astype(np.uint8)
    col = np.zeros_like(vis); tt = np.clip(tc,0,T)/T
    vis[Fz] = (0.4*vis[Fz] + 0.6*np.stack([255*(1-tt[Fz]), 0*tt[Fz], 255*tt[Fz]],-1)).astype(np.uint8)
    cv2.circle(vis,(int(ps[0]),int(ps[1])),6,(0,255,255),2)
    cv2.imwrite(S+f'auto_{name}.jpg', cv2.resize(vis[100:440], None, fx=1.6, fy=1.6))
    return V, tc, C, U, ps, t_last
for name, path in (('G','data/official_results/ballthendominos2_angle-5-domino_seed0.mp4'), ('R','experiments/06_resample/seed3/orig.mp4')):
    analyse(name, path)
