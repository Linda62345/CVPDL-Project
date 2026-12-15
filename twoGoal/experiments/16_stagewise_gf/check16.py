"""
16 第 30 步的檢查（Goal Force 推論在第 30 步呼叫）：只在「被撞的球提早動」時停（exit 1），其他都跑完（寧可多跑）。
  第 1 段：A 在母球離它 > 4r 時就動（或母球沒動）→ 停（15 驗證過的規則）；
  撞 B 的段：B 在撞它的球離它 > 8r 時就動 → 停（16 離線測：使用者判成功的 0 支誤殺）。
  bank 第 2 段：不停。
用法：python check16.py <預覽.mp4> <工作的 spec.json>
"""
import json, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import seg  # noqa: E402


def main(video, spec):
    sp = json.load(open(spec)); r = sp["r"]; st = sp["starts"]; res = dict(stop=False)
    try:
        tr = seg.track(video, st, r)
        if tr is not None and sp["check"] in ("A", "B"):
            thr = seg.EARLY_R if sp["check"] == "A" else seg.EARLY_B_R
            e, d, oh, ot = seg.early(tr[0], tr[1], r, thr)
            res.update(early=e, early_d=d, onset_hitter=oh, onset_target=ot, stop=bool(e))
    except Exception as ex:
        res["error"] = str(ex)
    json.dump(res, open(video + ".score.json", "w"), indent=1)
    print(f"[check16] {sp['check']} {res}", flush=True)
    return 1 if res["stop"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
