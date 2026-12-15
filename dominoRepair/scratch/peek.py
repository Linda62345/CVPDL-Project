import sys; sys.path.insert(0,'tools')
import numpy as np, cv2
from common import read_video
v=np.array(read_video(sys.argv[1])[0]); print(v.shape)
ts=[0,16,30,45,60,80]; ts=[t for t in ts if t<len(v)]
h=lambda f:cv2.resize(f,(416,240))
im=np.vstack([np.hstack([h(v[t]) for t in ts[:3]]),np.hstack([h(v[t]) for t in ts[3:]])])
cv2.imwrite(sys.argv[2],cv2.cvtColor(im,cv2.COLOR_RGB2BGR))
z=lambda f:cv2.resize(f[200:420,380:800],(630,330))
im=np.vstack([np.hstack([z(v[t]) for t in ts[:3]]),np.hstack([z(v[t]) for t in ts[3:]])])
cv2.imwrite(sys.argv[3],cv2.cvtColor(im,cv2.COLOR_RGB2BGR))
