import sys, cv2, numpy as np
out = sys.argv[1]; vids = sys.argv[2:]
idx = [0, 16, 32, 48, 64, 80]
rows = []
for v in vids:
    cap = cv2.VideoCapture(v); fr = []
    while True:
        ok, f = cap.read()
        if not ok: break
        fr.append(f)
    sel = [cv2.resize(fr[min(i, len(fr)-1)], (320, 192)) for i in idx]
    r = np.hstack(sel); cv2.putText(r, v.split('/')[-1][10:40], (4, 16), 0, 0.5, (0, 255, 255), 1); rows.append(r)
cv2.imwrite(out, np.vstack(rows))
