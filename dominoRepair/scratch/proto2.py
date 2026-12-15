import sys, numpy as np, cv2
sys.path.insert(0,'/home/yoyo/Desktop/Albert/cv_Final/CVPDL-Project/dominoRepair/tools')
from common import read_video
from skimage.graph import MCP_Geometric
S='/tmp/claude-1000/-home-yoyo-Desktop-Albert-cv-Final/610662ff-3791-4e43-9466-87a1d4849cfa/scratchpad/'
def analyse(name, path, fx, fy, manual=None):
    V = np.asarray(read_video(path)[0]); T,H,W,_ = V.shape
    ref = V[1].astype(np.int16)
    ch = np.abs(V.astype(np.int16) - ref).max(-1) > 30
    sus = ch[:-2] & ch[1:-1] & ch[2:]
    tc = np.where(sus.any(0), sus.argmax(0), -1)
    lab = cv2.cvtColor(V[1], cv2.COLOR_RGB2LAB).astype(np.float32)
    yy,xx = np.mgrid[:H,:W]
    patch = lab[(xx-fx)**2+(yy-fy)**2 <= 14**2]
    mu = np.median(patch,0); sd = 1.4826*np.median(np.abs(patch-mu),0)+4
    like = (np.abs(lab-mu)/sd).max(-1) < 3.5
    like = cv2.morphologyEx(like.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7,7),np.uint8))
    # chain = object-like pixels connected to the pushed object, allowing gaps of ~g px
    g = 31
    n, cc = cv2.connectedComponents(cv2.dilate(like, np.ones((g,g),np.uint8)))
    C = (like>0) & (cc == cc[fy,fx])
    U = cv2.morphologyEx((C & (tc<0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5,5),np.uint8))>0
    Fz = C & (tc>=0)
    cnt = np.bincount(tc[Fz], minlength=T)
    print(name,'mu',np.round(mu),'sd',np.round(sd,1),'C',C.sum(),'U',U.sum(),'F',Fz.sum())
    print('  new chain px per frame:', cnt.tolist())
    # wavefront path: centroid of newly changed chain pixels per frame
    path_pts = {t:(xx[Fz&(tc==t)].mean(), yy[Fz&(tc==t)].mean()) for t in range(T) if cnt[t] >= 60}
    print('  front:', ' '.join(f'{t}:({int(x)},{int(y)})' for t,(x,y) in path_pts.items()))
    return V,tc,C,U,Fz,cnt,path_pts
for name, path in (('G','data/official_results/ballthendominos2_angle-5-domino_seed0.mp4'), ('R','experiments/06_resample/seed3/orig.mp4')):
    analyse(name, path, 424, 365)
