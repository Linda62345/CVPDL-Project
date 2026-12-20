# twoGoal：雙目標力

> **最終採用實驗 17**（[`experiments/17_learned_alt_plan/`](experiments/17_learned_alt_plan/README.md)）：目標力在第一顆球上（A 球），和 prompt 一起規劃，邊跑邊學。整體表現在所有實驗裡最好：
> - **以場景算**（每個場景試 4 支，至少 1 支成功就算這個場景成功）：**4 / 8 個場景成功（50%）**：pool1、pool2、pool4、pool8。
> - **以影片算**：使用者確認成功 9 / 32 支（28%）。pool8 4/4、pool1 3/4、pool2 1/4、pool4 1/4。
> - **pool1 第一次成功**：之前所有實驗都沒有確認成功過，規劃器原本還判斷它做不到。
> - automatic verifier 判成功 10 支，使用者確認 9 支成功，誤判 1 支（g4_pool6b），所以可以用它邊跑邊學。
> - 只用一個目標力，加在第一顆球上（A 球），這是 Goal Force 原本的使用方式，不需要改成推母球的直接力。
>
> 各實驗的比較見 [`docs/report.md`](docs/report.md)。

使用者在一張撞球照片上畫兩支箭頭，分別指定 A 球和 B 球要被推的方向；系統只能推白球一次。
問題：Goal Force 一次只能處理一個目標。我們的做法是**先用 world model 模擬、共同規劃推法，再用 Goal Force 生成影片**。

完整計劃書：[`docs/research_plan_v3.md`](docs/research_plan_v3.md)；所有討論和決定：[`docs/discussion_log.md`](docs/discussion_log.md)。

- 各實驗的 prompt 和箭頭怎麼設計、差在哪裡：[`experiments/README_prompts.md`](experiments/README_prompts.md)
- 影片、縮圖、預覽圖放在哪裡：[`experiments/README_videos.md`](experiments/README_videos.md)
- 成功影片紀錄與分析：[`experiments/SUCCESS_VIDEOS.md`](experiments/SUCCESS_VIDEOS.md)；實驗說明：[`experiments/GUIDE.md`](experiments/GUIDE.md)
- 實驗之間的相依：`01_baseline/make_inputs.py` 定義了所有場景（球的位置、裁切），後面的實驗都會 import 它；實驗 17 用到哪些其他實驗的程式，見 [17 的 README 第 8.1 節](experiments/17_learned_alt_plan/README.md)

## 結果總表

| 實驗 | 設定 | 以場景算（每個場景支數） | 以影片算 | 說明 |
|---|---|---|---|---|
| 01_baseline | 單一箭頭 | 0/8（4） | 0/32 | 箭頭放 B 時，8/16 支母球直接撞 B（走捷徑） |
| 02_dual | 兩個光點，零樣本 | 1/8（2，pool4 4）：pool8 | 1/18 | 13/18 支比較像「只給 A 箭頭」；只有 pool8 order 第二支箭頭有明顯效果 |
| 03_dual_new_prompt | 兩個光點 + 路徑 caption | 1/8（1）：pool8 | 1/8 | 寫出路徑沒有改善；母球大多只完成第一段 |
| 04_planner_sim | 模擬層，15 組配對 | — | 只看 A 0%、先 A 後 B 27%、共同規劃 100% | 100% 是建構保證；加雜訊後 13–20% |
| 05 B1 | 規劃器算出 A 的精確目標力 | 1/8（1）：pool8 | 1/8 | 常常不是母球去撞 A |
| 05 B2 | 規劃器算出白球的直接力 | 2/8（1）：pool7、pool8 | 2/8 | 第一段最準：8/8 母球照規劃出發、7/8 撞到 A |
| 07 B2v2 | 規劃器 v2 + 直接力 | 2/8（1，pool4、pool7 3）：pool7、pool8 | 2/12 | pool7 3 個 seed 只有 seed 2 使用者判成功（驗證器判 3/3，偏樂觀） |
| 07 B2naive | 母球直接瞄準 A 推（對照） | 1/8（1）：pool2 | 1/8 | 規劃（B2v2）沒有明顯贏過直接瞄準 |
| 07 B1v2、B1delay | 目標力（延後 / 不延後） | 1/2（6，只跑 pool4、pool7）：pool4 | 1/12 | pool4 只有 B1v2 seed 2 成功；pool7 都是 A 自己動 |
| 08 提早驗證 | 第 20 步的預覽 | — | 5/6 和最後影片一致 | 可省約 37% GPU 時間 |
| 09_alt_goal | 做不到時改用離使用者箭頭最近、做得到的目標 + 直接力 | 1/2（只跑 pool5 6、pool6b 3）：pool5 | 3/9 | 規劃落在可行區邊緣時，結果會隨 seed 改變 |
| 10_learned_planner | learned planner（forward model + inverse model，學 07 的模擬器）+ 直接力 | 3/8（2）：pool2、pool7、pool8 | 4/16 | 角度和 07 成功的只差 1–2°，沒有帶來新打法；模擬裡的好推法不保證影片成功 |
| 11_wm_plan | 用「學 Goal Force 行為的 world model」規劃，caption 寫使用者的目標方向 | 2/8（1–3）：pool2、pool7 | 3/15 | caption 不寫方向就 0/3：寫方向是 B 被撞到的必要條件；只換 B 的箭頭時，B 的方向不會跟著改（0/4） |
| 12–14 | 閉環規劃（Goal Force 當 world model）、MYRIAD 規劃器、掃角度 | — | — | 中途停止或沒有產生影片，資料夾沒有進 repo；經過見 `docs/discussion_log.md` 12/08 |
| 15 直接力 | 物理先驗 + Bayesian optimization，邊跑邊學 | 3/8（3，pool5 4）：pool3、pool7、pool8 | 3/25 | 三組合計 8/73；還有 5 支自動成功沒看，都在已成功的場景 |
| 15 目標力 | 同上，目標力在 A | 3/8（3）：pool2、pool6b、pool8 | 3/24 | 設定最接近 17 |
| 15 兩者都給 | 同上，直接力 + 目標力 | 2/8（3）：pool6b、pool8 | 2/24 | |
| 16_stagewise_gf | 參考 SPIRAL：分段生成（C 撞 A、A 撞 B），每段檢查、失敗重做 | 1/6（1–3，pool1、pool3 沒跑）：pool8 | 1/12（中途停止；完整影片 9 支） | 使用者判「跑得更差」：用上一段的偏差去補償等於在追雜訊，碰撞切開後也不好接 |
| **17_learned_alt_plan（最終）** | 目標力在第一顆球上（A 球）+ prompt 一起規劃，邊跑邊學 | **4/8（4）：pool1、pool2、pool4、pool8** | **9/32** | **pool1 第一次成功**；automatic verifier 判成功 10 支，誤判 1 支；pool7、pool6b 都是 A 提早動 |

- 成功都是使用者看過影片確認的（定義：順序對，不要求方向）；01–11 的成功影片清單見 [`experiments/SUCCESS_VIDEOS.md`](experiments/SUCCESS_VIDEOS.md)，15、16 見各自的 `results/user_labels.json`，17 見 `experiments/17_learned_alt_plan/results/user_labels.json`。
- **以場景算**：這個實驗跑過的場景裡，至少 1 支成功的場景數；括號是每個場景跑了幾支。支數越多越容易成功，所以只有每個場景支數相同時才能直接比。最公平的對照是 15 目標力組和 17 的前 3 輪（都是只給 A 一個 goal force、每個場景 3 支）：15 是 3/8 個場景、3/24 支；17 是 4/8 個場景、7/24 支。

## 重現

```bash
# 在 repo 根目錄（CVPDL-Project/），先照根目錄 README 安裝環境
PY=goal-force/venv/bin/python
$PY twoGoal/experiments/01_baseline/make_inputs.py              # 其他實驗依序同理
$PY twoGoal/experiments/04_planner_sim/planner.py               # 模擬層，只用 CPU
nohup bash twoGoal/experiments/05_plan_to_video/run_plan.sh &   # GPU，每支約 21 分鐘
```
