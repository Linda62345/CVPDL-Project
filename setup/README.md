# 共用環境

所有子題都用同一份 Goal Force 程式和權重，避免版本不同造成結果對不上。

| 檔案 | 用途 |
|---|---|
| `install.sh` | clone 原版 goal-force（固定 commit `2d0209d`）、套用 patch、建 venv、下載權重 |
| `goal-force.patch` | 我們對原版的所有修改（`scripts/inference/inference_goal_force.py`、`src/goal_force/wan_video_new.py`） |

## 目前的修改
- `--merge_rows`（twoGoal 加的）：把 CSV 的每一列控制訊號加總成**一支**影片（兩個目標力同時放進去）。不加這個參數時，行為和原版完全一樣。
- `--goal2_start F`（dominoRepair 加的，配合 `--merge_rows`）：第 2 列以後的目標力在第 F 幀之前不出現，之後才出現並走完整段位移。
  用在「這個力應該在影片後段才作用」的情況（例：連鎖走到彎道時才去推後排）。預設 0 = 和原本一樣。
- `--drop_row1_goal`（配合 `--merge_rows`）：把第 1 列的控制訊號清成 0，只留第 2 列以後的目標力（分段生成的第二段用）。
- `--repaint_video / --repaint_mask / --repaint_tag`（dominoRepair 加的）：局部重畫。去噪的每一步把遮罩外的 latent 換成
  「`repaint_video` 加上同等噪聲」，只有遮罩內（`.npy`，latent 空間 `[21, 60, 104]`，1 = 重畫）由模型重新生成。
  pipeline 對應的新參數是 `repaint_video`、`repaint_mask`；不給時行為和原版完全一樣。遮罩用 `dominoRepair/tools/regen.py mask` 產生。
  - `--repaint_resample R --repaint_resample_steps N`：RePaint 重取樣，前 N 步每步多做 R 次「去噪 → 加噪回去 → 再去噪」（預設 0 = 關）。
  - `--init_video V --init_strength S`：不從純噪聲開始，而是從影片 V 加噪到 `denoising_strength = S` 開始（預設不用）。
  - 遮罩的值可以是 0–1 之間的數 m：那一塊先鎖成原影片，去噪到噪聲 σ < m 才放開重畫（`regen.py mask --ease` 會產生；用來讓重畫起點沿用原片的大致結構）。0／1 的遮罩行為不變。

## 要改 goal-force 時
1. 規則：**只加新參數，不改預設行為**，以免影響別人的實驗。
2. 在 `goal-force/` 裡改完後，重新產生 patch：
   ```bash
   cd goal-force && git diff > ../setup/goal-force.patch
   ```
3. 開 PR，請至少一位組員 review；在上面的「目前的修改」補一行說明。
4. 其他人 pull 之後，在 `goal-force/` 裡執行 `git checkout . && git apply ../setup/goal-force.patch`。

## 執行注意（RTX 5090，32 GB）
- 要設 `VRAM_LIMIT_GB=16` 和 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`，否則會 OOM。
- 載入模型約 5–6 分鐘，每支影片（81 幀）約 21 分鐘。
- 一張 GPU 同時只跑一個工作。
