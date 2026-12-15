"""strip.py out.jpg y0 y1 x0 x1 t1,t2,... name=path[:offset] ...  → 每支影片一列的放大關鍵幀"""
import sys, numpy as np, cv2
sys.path.insert(0, '/home/yoyo/Desktop/Albert/cv_Final/CVPDL-Project/dominoRepair/tools')
from common import read_video
out, y0, y1, x0, x1 = sys.argv[1], *map(int, sys.argv[2:6])
ts = [int(t) for t in sys.argv[6].split(',')]
rows = []
for spec in sys.argv[7:]:
    name, path = spec.split('=', 1); off = 0
    if ':' in path: path, off = path.rsplit(':', 1); off = int(off)
    v = read_video(path)[0]
    sc = 400 / (x1 - x0)
    cells = [cv2.putText(cv2.resize(np.array(v[min(t + off, len(v) - 1)])[y0:y1, x0:x1], None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC).copy(), f'{name} {t}', (6, 22), 0, 0.6, (255, 255, 0), 2) for t in ts]
    rows.append(np.hstack(cells))
cv2.imwrite(out, cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR))
