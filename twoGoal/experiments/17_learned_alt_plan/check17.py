"""
17 第 30 步的檢查（Goal Force 推論在第 30 步呼叫），結果寫 <預覽>.score.json，exit 1 = 停。
停：15 的規則（08 驗證器分數 < 2.5 且順序不對）；A 提早動（母球離 A > 4r 或母球沒動）；B 提早動（撞它的球都離 B > 8r）。
用法：python check17.py <預覽.mp4> <場景>
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "16_stagewise_gf")); sys.path.insert(0, os.path.join(EXP, "08_verify_loop"))
import seg, analyze  # noqa: E402
from verifier import judge  # noqa: E402


def main(video, sc):
    S = seg.scene(sc); r = S["r"]; res = dict(stop=False)
    try:
        j = judge(video, S["C"].tolist(), S["A"].tolist(), S["B"].tolist(), S["thA"], S["thB"], r); j.pop("traj", None)
        res.update(score=j["score"], seq_ok=j["seq_ok"]); res["stop"] = bool(j["score"] < 2.5 and not j["seq_ok"])
        pc, pa, pb = seg.track(video, [S["C"], S["A"], S["B"]], r)
        e, d, oc, oa = seg.early(pc, pa, r); res.update(early_A=e, early_A_d=d)
        bd, be, jj, db = analyze.b_done(pb, [pc, pa], r); res.update(early_B=be, B_hit_d=db)
        res["stop"] = bool(res["stop"] or e or be)
    except Exception as ex:          # 追蹤失敗就不停（寧可多跑）
        res["error"] = str(ex); res["stop"] = False
    json.dump(res, open(video + ".score.json", "w"), indent=1, default=float)
    print(f"[check17] {res}", flush=True)
    return 1 if res["stop"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
