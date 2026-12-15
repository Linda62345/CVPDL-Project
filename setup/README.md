# 共用環境

所有子題都用同一份 Goal Force 程式和權重，避免版本不同造成結果對不上。

| 檔案 | 用途 |
|---|---|
| `install.sh` | clone 原版 goal-force（固定 commit `2d0209d`）、套用 patch、建 venv、下載權重 |
| `goal-force.patch` | 我們對原版的所有修改（目前只改 `scripts/inference/inference_goal_force.py`） |

## 目前的修改
- `--merge_rows`（twoGoal 加的）：把 CSV 的每一列控制訊號加總成**一支**影片（兩個目標力同時放進去）。不加這個參數時，行為和原版完全一樣。
- `--preview_steps k1 k2 …`（twoGoal 加的）：在這些去噪步把模型當下預測的完整影片解碼存成 `<名稱>-preview_step<k>.mp4`（改了 `src/goal_force/wan_video_new.py`，加 `preview_hook`）。最後的影片不受影響；不加這個參數時行為和原版一樣。
- `--delay_goal`（twoGoal 加的）：讀 CSV 的 `target_start_frame` 欄，目標力的光點停在原地直到那一幀才開始移動（終點不變）。不加這個參數時，行為和原版完全一樣。
- `--stop_after_preview`（twoGoal 加的，實驗 12）：搭配 `--preview_steps`，存完最後一個預覽就停，不產生最後影片（用來先篩候選）。如果那個預覽已經存在，就跳過這個工作。不加這個參數時行為不變。
- `--job_queue <資料夾>`（twoGoal 加的，實驗 12）：模型只載入一次，從資料夾依檔名順序讀工作檔（`<名稱>.json`：csv、seed、output_dir、preview_steps、mode），做完移到 `done/`；資料夾裡出現 `STOP` 就結束。mode = `check` 時，在最後一個預覽步呼叫 `check_cmd`（`{preview}` 換成預覽檔路徑），exit code 1 就停、其他就跑完。不加這個參數時行為不變。

## 要改 goal-force 時
1. 規則：**只加新參數，不改預設行為**，以免影響別人的實驗。
2. 在 `goal-force/` 裡改完後，重新產生 patch：
   ```bash
   cd goal-force && git diff > ../setup/goal-force.patch
   ```
3. 開 PR，請至少一位組員 review；在上面的「目前的修改」補一行說明。
4. 其他人 pull 之後，在 `goal-force/` 裡執行 `git checkout . && git apply ../setup/goal-force.patch`。

## 權重放哪裡
- 權重很大（Wan2.2 約 118 GB + Goal Force checkpoint 7.5 GB），用 symbolic link 指過去，不要複製。
- 目前這台機器的權重在 `/service/flux/linda623458/gf_weights/`（`models/`、`checkpoints/goal_force/`）。
- 同一台機器上的組員：`GF_WEIGHTS=/service/flux/linda623458/gf_weights bash setup/install.sh`，會自動建立連結，不用重新下載（需要該資料夾的讀取權限）。

## 執行注意（RTX 5090，32 GB；12/08 起也在 RTX 4090，24 GB）
- 要設 `VRAM_LIMIT_GB=16` 和 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`，否則會 OOM。
- 載入模型約 5–6 分鐘，每支影片（81 幀）約 21 分鐘。
- 一張 GPU 同時只跑一個工作。
