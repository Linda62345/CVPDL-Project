"""
15 第 30 步的檢查（Goal Force 推論在第 30 步呼叫）：追蹤預覽影片、打分數，結果寫到 <預覽>.score.json。
停止規則（第 0 步驗證過，01–11 的完整影片 0/19 誤殺）：分數 < 2.5 而且順序不對（seq_ok = 0）→ exit 1（停），否則 exit 0（跑完）。
有目標力的做法（outputs_goal、outputs_both）另外：A 在母球離它 > 4r 時就開始動（或母球沒動）→ 停（physics.early_A）。
用法：python check_step30.py <預覽.mp4> <場景>
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "08_verify_loop")); sys.path.insert(0, HERE)
from verifier import judge  # noqa: E402
import physics as PH  # noqa: E402

THR = 2.5


ABORT = os.path.join(HERE, "results", "abort_tids.txt")   # 設計改掉、不用跑完的工作（一行一個編號）


def main(video, sc):
    if os.path.exists(ABORT) and any(t.strip() and f"/{t.strip()}/" in video for t in open(ABORT)):
        json.dump(dict(aborted=True, stop=True), open(video + ".score.json", "w")); print("[check] aborted (design changed)", flush=True); return 1
    S = PH.scene(sc)
    try:
        r = judge(video, S["C"].tolist(), S["A"].tolist(), S["B"].tolist(), S["thA"], S["thB"], S["r"])
    except Exception as e:      # 追蹤失敗就不要停（寧可多跑）
        print("[check] error", e, flush=True); return 0
    if r is None: return 0
    r.pop("traj", None); r["stop"] = bool(r["score"] < THR and not r["seq_ok"]); r["thr"] = THR
    if "/outputs_goal/" in video or "/outputs_both/" in video:     # 有目標力的做法：A 提早動也停（使用者 12/09）
        try:
            e, d, oc, oa = PH.early_A(video, S); r.update(early_A=e, early_d=d, onset_cue=oc, onset_A=oa)
            if e: r["stop"] = True; print(f"[check] A moved early (cue {d}r away, onset cue {oc} A {oa})", flush=True)
        except Exception as ex:
            print("[check] early error", ex, flush=True)
    json.dump(r, open(video + ".score.json", "w"), indent=1)
    print(f"[check] score {r['score']} seq_ok {r['seq_ok']} -> {'stop' if r['stop'] else 'continue'}", flush=True)
    return 1 if r["stop"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
