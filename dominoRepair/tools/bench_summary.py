"""把瑕疵基準的 *_bench.json 整理成 markdown 表（bench_summary.md）。

  python bench_summary.py <bench_dir>
"""
import glob
import json
import os
import sys

ORDER = ["degraded", "anchor", "vace_ref", "vace_inpaint"]
NAMES = {"degraded": "失真（未修）", "anchor": "**v2 anchor**", "vace_ref": "VACE + 參考圖", "vace_inpaint": "VACE inpaint"}
KINDS = ["blur", "melt", "vanish", "smear"]


def main(d):
    res = {}
    for p in glob.glob(os.path.join(d, "*_bench.json")):
        r = json.load(open(p))
        b = os.path.basename(p)[:-len("_bench.json")]
        kind, method = b.split("__")
        res[(kind, method)] = r
    lines = ["| 方法 | " + " | ".join(f"{k} 區域 PSNR↑" for k in KINDS) + " | 平均 | 區域外 PSNR | 清晰度/真值 | 點數/真值 | 偵測 recall | 偵測 precision |",
             "|---" * (len(KINDS) + 7) + "|"]
    for m in ORDER:
        rows = [res.get((k, m)) for k in KINDS]
        if not any(rows):
            continue
        vals = [r["psnr_region"] if r else None for r in rows]
        avg = sum(v for v in vals if v is not None) / max(1, sum(v is not None for v in vals))
        out = [r["psnr_outside"] for r in rows if r]
        rec = [r["recall"] for r in rows if r and "recall" in r]
        pre = [r["precision"] for r in rows if r and "precision" in r]
        f = lambda v: f"{v:.1f}" if v is not None else "–"
        shr = [r["sharp_ratio"] for r in rows if r and "sharp_ratio" in r]
        pir = [r["pips_ratio"] for r in rows if r and "pips_ratio" in r]
        lines.append(f"| {NAMES.get(m, m)} | " + " | ".join(f(v) for v in vals) + f" | {avg:.1f} | {sum(out) / len(out):.1f} | "
                     + (f"{sum(shr) / len(shr):.2f} | " if shr else "– | ") + (f"{sum(pir) / len(pir):.2f} | " if pir else "– | ")
                     + (f"{sum(rec) / len(rec):.2f}" if rec else "–") + " | " + (f"{sum(pre) / len(pre):.2f}" if pre else "–") + " |")
    md = "\n".join(lines)
    open(os.path.join(d, "bench_summary.md"), "w").write(md + "\n")
    print(md)


if __name__ == "__main__":
    main(sys.argv[1])
