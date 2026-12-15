"""俯視比對：暗線 = 忠實版（raw），亮線 = 修正版（fixed），洋紅圈 = 修正版的接觸位置。→ check/versions_topview.jpg"""
import json, numpy as np, cv2
tiles = []
for rid in ["g1_pool1", "g2_pool2", "g1_pool8", "g2_pool8", "g1_pool4"]:
    img = np.full((420, 700, 3), 40, np.uint8)
    for ver, th in (("raw", 1), ("fixed", 2)):
        d = json.load(open(f"viewer/models/{rid}_{ver}.json")); T = np.array(d["tracks"]); c = np.array(d["center"]); sx, sz = d["span"]
        s = min(640 / sx, 360 / sz) if sx >= sz else min(640 / sz, 360 / sx)
        def px(p):
            x, z = p[..., 0] - c[0], p[..., 2] - c[2]
            if sx < sz: x, z = z, x
            return np.stack([350 + x * s, 215 + z * s], -1).astype(np.int32)
        if ver == "raw": cv2.rectangle(img, tuple(px(np.array([c[0] - sx / 2, 0, c[2] - sz / 2]))), tuple(px(np.array([c[0] + sx / 2, 0, c[2] + sz / 2]))), (60, 140, 60), 2)
        ix = [d["ball_nodes"].index(n) for n in d["cab_nodes"]]
        for k, i in enumerate(ix):
            col = [(255, 255, 255), (60, 60, 255), (0, 220, 255)][k]
            if ver == "raw": col = tuple(int(v * 0.45) for v in col)
            cv2.polylines(img, [px(T[:, i])], False, col, th, cv2.LINE_AA)
        if ver == "fixed":
            R = np.array(d["radii"])
            for e in d["events"]:
                for q in (ix[e["h"]], ix[e["x"]]): cv2.circle(img, tuple(px(T[e["s"], q])), max(2, int(R[q] * s)), (255, 0, 255), 1)
    cv2.putText(img, rid + "  dim=raw  bright=fixed  magenta=contact", (8, 20), 0, 0.5, (230, 230, 230), 1)
    tiles.append(img)
tiles.append(np.full_like(tiles[0], 20))
cv2.imwrite("check/versions_topview.jpg", np.vstack([np.hstack(tiles[i:i + 2]) for i in (0, 2, 4)]))
