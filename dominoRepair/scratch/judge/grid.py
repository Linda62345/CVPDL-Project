# grid.py out.jpg scene turn seeds...  -> rows: seed s direct / L1 (/ L12 if exists), 8 frames each
import sys, glob, cv2, numpy as np
out, n, t = sys.argv[1:4]; seeds = sys.argv[4:]
G = 'experiments/11_two_turn/gf_outputs'; idx = [0, 10, 20, 30, 40, 50, 65, 80]; rows = []
for s in seeds:
    for v in ['', 'L1', 'L12']:
        g = glob.glob(f'{G}/*_{n}_{t}{v}__*seed_{s}.mp4')
        if not g: continue
        cap = cv2.VideoCapture(g[0]); fr = []
        while True:
            ok, f = cap.read()
            if not ok: break
            fr.append(f)
        r = np.hstack([cv2.resize(fr[min(i, len(fr) - 1)], (240, 138)) for i in idx])
        cv2.putText(r, f's{s} {v or "direct"}', (4, 16), 0, 0.55, (0, 255, 255), 2); rows.append(r)
cv2.imwrite(out, np.vstack(rows))
