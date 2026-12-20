"""
17：第 30 步 verifier（提早停止）省下多少 GPU 時間 → results/timing17.md。只用 CPU。
資料：outputs/<場景>/<影片>/timings.jsonl（GPU 伺服器每支寫一行：event = video 跑完整支 / preview_only 第 30 步停掉；sec = 純 GPU 時間，不含載入模型）。
- 平均值不算每次啟動 GPU 伺服器後的第 1 支（暖機，比之後的慢 400–1000 秒）：17 啟動兩次，第 1 支是 g1_pool7、g3_pool5。
- 沒有 verifier 的話，每支停掉的都要跑完：多花 = 停掉支數 × (整支平均 − 停掉平均)。
- 載入模型（每次啟動約 1585 秒，logs/server.log，不進 git）有沒有 verifier 都一樣，另外列。
用法：python timing17.py
"""
import glob, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
WARMUP = {"g1_pool7", "g3_pool5"}
MODEL_LOAD = [1575.5, 1593.4]  # logs/server.log 的 [timing] model load


def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(HERE, "outputs", "*", "*", "timings.jsonl"))):
        tid = os.path.basename(os.path.dirname(f))
        last = [json.loads(l) for l in open(f) if l.strip()][-1]  # 同一支重跑過的話取最後一次
        rows.append(dict(tid=tid, full=last["event"] == "video", sec=float(last["sec"])))
    assert len(rows) == 32, len(rows)
    st = [r for r in rows if r["tid"] not in WARMUP]
    F = [r["sec"] for r in st if r["full"]]; S = [r["sec"] for r in st if not r["full"]]
    f, s = sum(F) / len(F), sum(S) / len(S)
    n_stop = sum(not r["full"] for r in rows); n_full = len(rows) - n_stop
    actual = sum(r["sec"] for r in rows); cf = actual + n_stop * (f - s); load = sum(MODEL_LOAD)
    h = lambda x: f"{x / 3600:.2f}"
    L = ["# 實驗 17：第 30 步 verifier（提早停止）省下的 GPU 時間（timing17.py 產生）\n",
         "資料：outputs/*/*/timings.jsonl 的純 GPU 時間（RTX 4090，每支 50 步，第 30 步看預覽）。下面的百分比都是**生成時間**，不含載入模型。\n",
         "| | 支數 | 平均每支（不含暖機的第 1 支） |", "|---|---|---|",
         f"| 整支跑完 | {n_full} | {f:.0f} 秒（{f / 60:.1f} 分） |",
         f"| 第 30 步停掉 | {n_stop} | {s:.0f} 秒（{s / 60:.1f} 分） |", "",
         f"- 每停掉一支省 {f - s:.0f} 秒（{(f - s) / 60:.1f} 分），那支少花 {(f - s) / f * 100:.1f}%。",
         f"- 32 支實際花 {h(actual)} 小時；如果每支都跑完要 {h(cf)} 小時。",
         f"- **共省 {h(cf - actual)} 小時，佔沒有 verifier 時的 {(cf - actual) / cf * 100:.1f}%（只算生成時間，不含載入模型）。**",
         f"- 載入模型 2 次共 {h(load)} 小時，有沒有 verifier 都一樣；算進去的話是 {h(actual + load)} vs {h(cf + load)} 小時（省 {(cf - actual) / (cf + load) * 100:.1f}%）。",
         f"- 暖機的第 1 支（{'、'.join(sorted(WARMUP))}）算在總時間裡，但不算平均。",
         f"- 停掉的 {n_stop} 支沒有跑完，不知道其中有沒有其實會成功的（誤殺率未知）。"]
    open(os.path.join(HERE, "results", "timing17.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
