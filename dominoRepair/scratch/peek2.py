import sys; sys.path.insert(0,'tools')
import numpy as np, cv2
from common import read_video
v=np.array(read_video(sys.argv[1])[0])
z=lambda f,b:cv2.resize(f[b[0]:b[1],b[2]:b[3]],((b[3]-b[2])*3,(b[1]-b[0])*3))
A=(250,400,580,740)
im=np.vstack([np.hstack([z(v[t],A) for t in [40,46,52,58,64]]),np.hstack([z(v[t],A) for t in [68,72,76,80,80]])])
cv2.imwrite(sys.argv[2],cv2.cvtColor(im,cv2.COLOR_RGB2BGR))
