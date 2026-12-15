import sys, glob, cv2, numpy as np
out, n, t, s = sys.argv[1:5]
G='experiments/11_two_turn/gf_outputs'; idx=[0,12,24,36,48,60,70,80]; rows=[]
for v in ['', 'L1']:
    g=glob.glob(f'{G}/*_{n}_{t}{v}__*seed_{s}.mp4'); cap=cv2.VideoCapture(g[0]); fr=[]
    while True:
        ok,f=cap.read()
        if not ok: break
        fr.append(f)
    ims=[cv2.resize(fr[min(i,len(fr)-1)],(480,276)) for i in idx]
    cv2.putText(ims[0], v or 'direct',(6,28),0,0.9,(0,255,255),2)
    rows += [np.hstack(ims[:4]), np.hstack(ims[4:])]
    rows.append(np.zeros((8,1920,3),np.uint8))
cv2.imwrite(out,np.vstack(rows))
