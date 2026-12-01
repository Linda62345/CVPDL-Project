# 影片放在哪裡、怎麼看

以下路徑都相對於 `twoGoal/experiments/`。

## 一、生成的影片

| 實驗 | 影片資料夾 | 數量 | 縮圖（最快看懂） |
|---|---|---|---|
| 01_baseline | `01_baseline/outputs/goal/`、`01_baseline/outputs/order/` | 16 + 16 | `01_baseline/results/sheets/{goal,order}/` |
| 02_dual | `02_dual/outputs/goal/`、`02_dual/outputs/order/` | 9 + 9 | `02_dual/results/sheets/{goal,order}/` |
| 03_dual_new_prompt | `03_dual_new_prompt/outputs/` | 8 | `03_dual_new_prompt/results/sheets/` |
| 05_plan_to_video B1 | `05_plan_to_video/outputs/B1/` | 8 | `05_plan_to_video/results/sheets/*_B1.jpg` |
| 05_plan_to_video B2 | `05_plan_to_video/outputs/B2/` | 8 | `05_plan_to_video/results/sheets/*_B2.jpg` |

### 每支影片會有 5 個檔案

| 檔名結尾 | 內容 | 要看嗎 |
|---|---|---|
| `-with-prompt.mp4` | 生成的影片，疊上箭頭和 caption | **先看這個** |
| `.mp4` | 生成的影片，沒有任何疊圖 | 做追蹤、評分用 |
| `-control-signal.mp4` | 模型實際收到的控制訊號（光點） | 檢查箭頭是否給對 |
| `-image_condition.png` | 第一幀（輸入圖） | |
| `-text.json` | caption | |

### 檔名怎麼讀

```
step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__..._tgt_indirect_force_100.0__tgt_indirect_angle_215.3__goal2_0.40_0.12_100.0_215.3__seed_0-with-prompt.mp4
          ^場景    ^母球位置(比例)        ^第 1 個目標球位置          ^目標力力道              ^目標力角度                 ^第 2 個目標（只有 dual 類才有）
```

- 01_baseline：`arrowA` 和 `arrowB` 檔名的差別在 `tgt_coords`：箭頭在 A 球，或在 B 球。
- 02_dual、03_dual_new_prompt：檔名多一段 `__goal2_x_y_力道_角度`，就是第二支箭頭。
- B2：`prj_force`、`prj_angle` 有值（直接力），`tgt_indirect_force` 是 -1。
- 想從場景名稱找到對應的 CSV：看各資料夾的 `outputs/.../timings.jsonl`，每支影片都有記錄用了哪個 CSV。

## 二、建議先看的影片

| 影片 | 為什麼 |
|---|---|
| `02_dual/outputs/order/step-3000_pool8_…goal2_0.40_0.12_100.0_215.3__seed_0-with-prompt.mp4` | 目前唯一第二支箭頭有明顯效果的一支：母球撞紅球，再撞黃球，黃球往左下走。逐幀圖：`02_dual/results/pool8_order_fine_frames.jpg` |
| `01_baseline/outputs/goal/` 裡的 `pool*` arrowB 版本 | 典型的「走捷徑」失敗：母球跳過 A，直接撞 B |
| 同一個場景的 03、B1、B2 並排 | 比較「模型自己規劃」和「規劃器規劃」 |

## 三、輸入預覽（跑之前畫的箭頭圖）

| 實驗 | 預覽圖 |
|---|---|
| 01_baseline | `01_baseline/previews/all_arrow{A,B}_{goal,order}.jpg` |
| 02_dual | `02_dual/previews/` |
| 03_dual_new_prompt | `03_dual_new_prompt/previews/all_dualnew.jpg` |
| 04_planner_sim（模擬層，沒有影片） | `04_planner_sim/out/explain_pair0.png` |
| 05_plan_to_video | `05_plan_to_video/previews/all_plan.jpg`（洋紅 = 母球推法、黃虛線 = 目標、白綠橘線 = 模擬路徑） |

## 四、Goal Force 原作者的參考範例

不在這個 repo 裡，在安裝好的 `goal-force/`（repo 根目錄）底下：
- `goal-force/datasets/examples/multi-object-collision/`：原作者的多物體碰撞範例 CSV 和圖片（球撞骨牌、網球、單擺等），可以看他們的 caption 和箭頭怎麼寫。
- 原作者的示範影片在專案網頁：https://goal-force.github.io/

## 五、執行進度

- 每個實驗的 `logs/run_*.log`：一批跑完時，最後一行會是 `DONE ... videos=N/N`。
- 正在跑時：`tail -f <log 檔>`；GPU 使用狀況：`nvidia-smi`。
- logs 不進 git，只在跑實驗的那台機器上看得到。
