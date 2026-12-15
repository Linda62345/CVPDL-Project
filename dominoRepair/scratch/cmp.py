import sys; sys.path.insert(0,'dominoRepair/tools')
import numpy as np, cv2
from common import read_video
# usage: cmp.py out.jpg crop(y0,y1,x0,x1) scale ts(comma) video...
out=sys.argv[1]; y0,y1,x0,x1=map(int,sys.argv[2].split(',')); sc=float(sys.argv[3]); ts=list(map(int,sys.argv[4].split(',')))
rows=[]
for p in sys.argv[5:]:
    v=read_video(p)[0]
    rows.append(np.hstack([cv2.putText(cv2.resize(np.asarray(v[min(t,len(v)-1)])[y0:y1,x0:x1],None,fx=sc,fy=sc,interpolation=cv2.INTER_CUBIC),str(t),(5,20),0,0.6,(255,255,0),2) for t in ts]))
cv2.imwrite(out,cv2.cvtColor(np.vstack(rows),cv2.COLOR_RGB2BGR))
