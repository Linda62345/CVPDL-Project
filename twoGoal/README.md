# twoGoal：雙目標力

> **最終採用實驗 17**（[`experiments/17_learned_alt_plan/`](experiments/17_learned_alt_plan/README.md)）：goal force 加在 A 上，和 prompt 一起規劃，邊跑邊學。整體表現在所有實驗裡最好：
> - 使用者確認成功 4 / 19 支（21%），加上幾乎成功 1 支是 26%；成功分散在 pool1、pool2、pool8，pool4 幾乎成功，不只集中在最容易的場景。
> - **pool1 第一次成功**：之前所有實驗都沒有確認成功過，規劃器原本還判斷它做不到。
> - automatic verifier 判成功的 5 支，使用者看過全部是成功或幾乎成功，沒有誤判，所以可以放心用它邊跑邊學。
> - 只用一支 goal force 箭頭（Goal Force 原本的使用方式），不需要改成推母球的 direct force。
>
> 各實驗的比較見 [`docs/report.md`](docs/report.md)。

使用者在一張撞球照片上畫兩支箭頭，分別指定 A 球和 B 球要被推的方向；系統只能推白球一次。
問題：Goal Force 一次只能處理一個目標。我們的做法是**先用 world model 模擬、共同規劃推法，再用 Goal Force 生成影片**。

完整計劃書：[`docs/research_plan_v3.md`](docs/research_plan_v3.md)；所有討論和決定：[`docs/discussion_log.md`](docs/discussion_log.md)。

- 各實驗的 prompt 和箭頭怎麼設計、差在哪裡：[`experiments/README_prompts.md`](experiments/README_prompts.md)
- 影片、縮圖、預覽圖放在哪裡：[`experiments/README_videos.md`](experiments/README_videos.md)
- 成功影片紀錄與分析：[`experiments/SUCCESS_VIDEOS.md`](experiments/SUCCESS_VIDEOS.md)；實驗說明：[`experiments/GUIDE.md`](experiments/GUIDE.md)

## 資料夾

```
twoGoal/
├── docs/            計劃書（proposal.md、research_plan_v3.md，舊版在 archive/）、討論紀錄、相關研究、figs/
├── data/photos/     8 張原始撞球照片（不要修改）
└── experiments/
    ├── 01_baseline/           原版 Goal Force、單一箭頭（A 或 B）× 2 種 caption，32 支
    ├── 02_dual/               兩個目標力放進同一支影片（--merge_rows，零樣本），18 支
    ├── 03_dual_new_prompt/    同上，caption 寫出完整路徑，8 支
    ├── 04_planner_sim/        2D 撞球 world model + 三種規劃器（只用 CPU）
    └── 05_plan_to_video/      規劃結果 → Goal Force：B1（精確目標力）、B2（直接力），各 8 支
```

每個實驗資料夾的內容大致相同：

| 檔案 / 資料夾 | 內容 |
|---|---|
| `make_*_inputs.py` | 產生 Goal Force 的輸入 CSV 和裁切後的圖片 → `data/`，預覽圖 → `previews/` |
| `run_*.sh` | 在 GPU 上跑生成（nohup、可中斷續跑），影片 → `outputs/` |
| `make_sheets*.py` | 每支影片做 3×3 縮圖 → `results/sheets/` |
| `results/` | 評分表和結果說明 |

實驗之間有相依關係：`01_baseline/make_inputs.py` 定義了所有場景（球的位置、裁切），後面的實驗都會 import 它。

## 結果總表

| 實驗 | 設定 | 雙目標成功 | 說明 |
|---|---|---|---|
| 01_baseline | 單一箭頭 | 0/32 | 箭頭放 B 時，8/16 支母球直接撞 B（走捷徑） |
| 02_dual | 兩個光點，零樣本 | 0/18 | 13/18 支比較像「只給 A 箭頭」；只有 pool8 order 第二支箭頭有明顯效果 |
| 03_dual_new_prompt | 兩個光點 + 路徑 caption | 0/8 | 寫出路徑沒有改善；母球大多只完成第一段 |
| 04_planner_sim | 模擬層，15 組配對 | 只看 A 0%、先 A 後 B 27%、共同規劃 100% | 100% 是建構保證；加雜訊後 13–20% |
| 05 B1 | 規劃器算出 A 的精確目標力 | **1/8**（pool8） | 常常不是母球去撞 A |
| 05 B2 | 規劃器算出白球的直接力 | **1/8**（pool7） | 第一段最準：8/8 母球照規劃出發、7/8 撞到 A |
| 07 B2v2 | 規劃器 v2 + 直接力，pool4、pool7 × 3 seed | **3/6**（pool7 3/3，自動判斷） | 成敗由場景決定，不是 seed |
| 07 B1v2、B1delay | 目標力（延後 / 不延後） | 0/12 | pool7 都是 A 自己動 |
| 08 提早驗證 | 第 20 步的預覽 | 5/6 和最後影片一致 | 可省約 37% GPU 時間 |
| 09_alt_goal | 做不到時改用離使用者箭頭最近、做得到的目標 + 直接力 | **3/9**（都是 pool5） | 規劃落在可行區邊緣時，結果會隨 seed 改變 |
| 10_learned_planner | learned planner（兩個 MLP 學 07 的模擬器）+ 直接力 | **4/16**（pool2 × 2、pool7、pool8） | 角度和 07 成功的只差 1–2°，沒有帶來新打法；模擬裡的好推法不保證影片成功 |
| 11_wm_plan | 用「學 Goal Force 行為的 world model」規劃，caption 寫使用者的目標方向 | **3/15**（pool2、pool7 × 2） | caption 不寫方向就 0/3：寫方向是 B 被撞到的必要條件；只換 B 的箭頭時，B 的方向不會跟著改（0/4） |
| 12–14 | 閉環規劃（Goal Force 當 world model）、MYRIAD 規劃器、掃角度 | — | 中途停止或沒有產生影片，資料夾沒有進 repo；經過見 `docs/discussion_log.md` 12/08 |
| 15_physics_gf_step30 | 物理先驗 + Bayesian optimization，邊跑邊學；直接力 / 目標力 / 兩者都給 | **6/72**（另 13 支自動成功還沒看） | 成功：pool3、pool7、pool8（直接力）；pool2、pool6b、pool8（目標力） |
| 16_stagewise_gf | 參考 SPIRAL：分段生成（C 撞 A、A 撞 B），每段檢查、失敗重做 | 12 支，中途停止，未確認 | 使用者判「跑得更差」：用上一段的偏差去補償等於在追雜訊，碰撞切開後也不好接 |
| **17_learned_alt_plan（最終）** | goal force 在 A + prompt 一起規劃，邊跑邊學 | **4/19**，加 1 支幾乎成功（pool1、pool2、pool8 × 2；pool4 幾乎） | **pool1 第一次成功**；automatic verifier 判成功的 5 支沒有誤判；pool7、pool6b 都是 A 提早動 |

09 以後的成功數都是使用者看過影片確認的（定義：順序對，不要求方向）；詳見 [`docs/report.md`](docs/report.md)。

## 重現

```bash
# 在 repo 根目錄（CVPDL-Project/），先照根目錄 README 安裝環境
PY=goal-force/venv/bin/python
$PY twoGoal/experiments/01_baseline/make_inputs.py              # 其他實驗依序同理
$PY twoGoal/experiments/04_planner_sim/planner.py               # 模擬層，只用 CPU
nohup bash twoGoal/experiments/05_plan_to_video/run_plan.sh &   # GPU，每支約 21 分鐘
```
