import sys; sys.path.insert(0,'tools')
import numpy as np, cv2
from common import read_video
v=np.array(read_video(sys.argv[1])[0])
c=lambda t:cv2.putText(cv2.resize(v[t][100:440,0:832],(624,255)),str(t),(5,20),0,0.7,(255,255,0),2)
ts=[0,16,28,36,44,52,64,80]
cv2.imwrite(sys.argv[2],cv2.cvtColor(np.vstack([np.hstack([c(t) for t in ts[:4]]),np.hstack([c(t) for t in ts[4:]])]),cv2.COLOR_RGB2BGR))
