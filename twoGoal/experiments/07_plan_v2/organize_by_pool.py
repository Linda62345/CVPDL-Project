"""把一次跑多個場景的輸出（outputs/_run_<條件>/）搬到 outputs/<場景>/<條件>/，並拆開 timings.jsonl。
用法：python organize_by_pool.py outputs/_run_B2naive B2naive"""
import json, os, shutil, sys
src, tag = sys.argv[1], sys.argv[2]
out = os.path.dirname(os.path.abspath(src))
for f in sorted(os.listdir(src)):
    if f.startswith("step-3000_pool"):
        scene = "pool" + f.split("_pool")[1].split("__")[0]
        d = os.path.join(out, scene, tag); os.makedirs(d, exist_ok=True)
        shutil.move(os.path.join(src, f), os.path.join(d, f))
tl = os.path.join(src, "timings.jsonl")
if os.path.exists(tl):
    for line in open(tl):
        e = json.loads(line)
        if e.get("event") == "video":
            scene = os.path.basename(e["csv"]).split("_")[0]
            with open(os.path.join(out, scene, tag, "timings.jsonl"), "a") as w:
                w.write(line)
    shutil.move(tl, os.path.join(src, "timings_all.jsonl"))
print("organized", tag)
