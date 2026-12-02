# 03 自己在 16 GB GPU 上重跑 Goal Force（官方骨牌場景）

- 輸入：`goal-force/datasets/examples/multi-object-collision/_ballthendominos_obj1_prompt1.csv`（目標力在紅球上，5°，350）
- Goal Force step-3000、seed 0、50 steps、81 幀；RTX 4070 Ti SUPER 16 GB，`VRAM_LIMIT_GB=8`，**3116 秒（約 52 分鐘）**。
- 結果：`gf_outputs/*seed_0.mp4`（with-prompt 版有目標力箭頭）。母球撞紅球、紅球撞第一張骨牌，連鎖倒下——16 GB 上可以重現原作者的結果。

## 子題 1 檢查（`seed0/`，去掉前 16 幀）
SAM2 找到 34 張骨牌；65 幀內倒下 3 張（這個 seed 的連鎖比較慢），**沒有任何骨牌「停住後壞掉」**（`n_rest_bad = 0`）。
所以最小介入的修復範圍是空的（`paste.json` 的 `n_active = 0`），輸出和原版逐像素相同——修復不會去動沒壞的影片。
因為 VACE 方法在空遮罩下也只會輸出原版，就沒有把剩下的方法跑完（省下約 30 分鐘 GPU）。

要評估這個 seed 的外觀修復，需要更長的影片（讓更多骨牌倒下）或更多 seed。
