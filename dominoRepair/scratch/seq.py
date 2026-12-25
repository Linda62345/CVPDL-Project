import sys;sys.path.insert(0,'tools');from common import read_video;import cv2,numpy as np
v=read_video(sys.argv[1])[0]
row=[]
for t in [29,30,31,32,33,34,35,36,37,38,40,44]:
  c=cv2.resize(v[t][250:400,640:800],(320,300),interpolation=cv2.INTER_CUBIC);cv2.putText(c,str(t),(5,25),0,0.8,(0,0,0),2);row.append(c)
cv2.imwrite(sys.argv[2],cv2.cvtColor(np.vstack([np.hstack(row[:6]),np.hstack(row[6:])]),cv2.COLOR_RGB2BGR))
