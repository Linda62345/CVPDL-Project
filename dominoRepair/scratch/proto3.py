import sys, numpy as np, cv2
sys.path.insert(0,'/home/yoyo/Desktop/Albert/cv_Final/CVPDL-Project/dominoRepair/tools')
from common import read_video
S='/tmp/claude-1000/-home-yoyo-Desktop-Albert-cv-Final/610662ff-3791-4e43-9466-87a1d4849cfa/scratchpad/'
def chain_region(V, tc, fx, fy, R=14, gap=31):
    """object-like pixels (colour of the pushed object) connected to it"""
    H,W = V.shape[1:3]
    fr = V[1]
    lab = cv2.cvtColor(fr, cv2.COLOR_RGB2LAB).astype(np.float32)
    yy,xx = np.mgrid[:H,:W]
    patch = lab[(xx-fx)**2+(yy-fy)**2 <= R**2]
    _, lbl, cen = cv2.kmeans(patch, 3, None, (cv2.TERM_CRITERIA_EPS+cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5), 5, cv2.KMEANS_PP_CENTERS)
    k = np.bincount(lbl.ravel()).argmax(); px = patch[lbl.ravel()==k]
    mu = px.mean(0); sd = px.std(0) + 3
    like = ((np.abs(lab-mu)/sd).max(-1) < 3.0).astype(np.uint8)
    like = cv2.morphologyEx(like, cv2.MORPH_CLOSE, np.ones((7,7),np.uint8))
    like = cv2.morphologyEx(like, cv2.MORPH_OPEN, np.ones((3,3),np.uint8))
    n, cc = cv2.connectedComponents(cv2.dilate(like, np.ones((gap,gap),np.uint8)))
    seeds = np.unique(cc[(tc>=0) & (like>0)])   # components touched by the motion
    C = (like>0) & (cc == cc[fy,fx])
    return C, mu, sd
def run(name, path, fx, fy):
    V = np.asarray(read_video(path)[0]); T,H,W,_ = V.shape
    ch = np.abs(V.astype(np.int16) - V[1].astype(np.int16)).max(-1) > 30
    sus = ch[:-2] & ch[1:-1] & ch[2:]
    tc = np.where(sus.any(0), sus.argmax(0), -1)
    C, mu, sd = chain_region(V, tc, fx, fy)
    U = cv2.morphologyEx((C & (tc<0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5,5),np.uint8))>0
    Fz = C & (tc>=0)
    print(name,'mu',np.round(mu),'sd',np.round(sd,1),'C',C.sum(),'U',U.sum(),'F',Fz.sum())
    vis = cv2.cvtColor(V[1].copy(), cv2.COLOR_RGB2BGR)
    vis[U] = (0.5*vis[U] + 0.5*np.array([0,255,0])).astype(np.uint8)
    vis[Fz] = (0.5*vis[Fz] + 0.5*np.array([255,0,255])).astype(np.uint8)
    cv2.imwrite(S+f'chain_{name}.jpg', vis)
for name, path, fx, fy in (('G','data/official_results/ballthendominos2_angle-5-domino_seed0.mp4',424,365), ('R','experiments/06_resample/seed3/orig.mp4',424,365),
        ('SL','experiments/08_new_images/spiral_left/orig_seed0.mp4',640,370), ('BC','experiments/08_new_images/blackcurve/orig_seed0.mp4',336,352)):
    run(name, path, fx, fy)
