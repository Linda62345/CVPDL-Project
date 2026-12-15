# one.py out.jpg scene tag[:seed] [tag[:seed] ...]  -> each tag: 8 frames in 2 rows
import sys, glob, cv2, numpy as np
out, n = sys.argv[1:3]; rows=[]
for k in sys.argv[3:]:
    t,s=(k.split(':')+['0'])[:2]
    g=glob.glob(f'experiments/11_two_turn/gf_outputs/*_{n}_{t}__*seed_{s}.mp4')
    if not g: print('missing',k); continue
    cap=cv2.VideoCapture(g[0]); fr=[]
    while True:
        ok,f=cap.read()
        if not ok: break
        fr.append(f)
    ims=[cv2.resize(fr[min(i,len(fr)-1)],(480,276)) for i in [0,12,24,36,48,60,70,80]]
    cv2.putText(ims[0],k,(6,28),0,0.9,(0,255,255),2); rows+=[np.hstack(ims[:4]),np.hstack(ims[4:]),np.zeros((8,1920,3),np.uint8)]
cv2.imwrite(out,np.vstack(rows))
