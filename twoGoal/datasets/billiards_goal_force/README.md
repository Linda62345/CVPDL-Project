# Goal Force 撞球測試素材

共有 8 個場景，每個場景有保留反光（`not_blured`）和去反光（`blured`）兩種版本。資料夾以場景內容配對。去反光原檔第 8 張對應 `scene_07`，第 7 張對應 `scene_08`。部分版本的來源裁切或解析度有差異，比較時請一起記錄。

每個場景資料夾包含一張 `input.jpg` 和兩個單列 CSV。圖片等比例縮放並補邊至 832 × 480。每對 CSV 共用同一張圖和箭頭設定，只有 caption 不同。

| CSV | 使用方式 |
| --- | --- |
| `cue.csv` | 指定球員用球桿擊打母球。建議先跑場景 01、06、07。 |
| `scene.csv` | 只描述球桌、球與固定鏡頭。可做文字條件對照，也適合球桿沒有對準母球的照片。 |

## 在 repo 根目錄執行

```bash
VRAM_LIMIT_GB=16 python scripts/inference/inference_goal_force.py \
  --device_id 0 --world_size 1 --seeds 0 \
  --control_signal_type goal_force \
  --model_ckpt_path checkpoints/goal_force/step-3000.safetensors \
  --output_dir outputs/billiards/scene_01_cue \
  --example_paths datasets/billiards_goal_force/not_blured/scene_01/cue.csv
```

測試另一個 caption 時請換成 `scene.csv` 並使用不同的 `--output_dir`。此分支在輸出已存在時會跳過，因此不同 caption 要分開存。

## 箭頭怎麼改

CSV 已填一組初始測試值。綠色箭頭起點選在預期受到撞擊的目標球，方向初始設為從參考來球朝目標球，力道使用 pilot 的 350。這些設定供試跑，還沒有經過影片驗證。

- `target_coordx`、`target_coordy` 選目標球。以左下角為原點，從畫面上方量到的像素 y 要換成 `480 − y`。
- `target_indirect_force_angle` 設方向。0° 向右、90° 向上、180° 向左、270° 向下。
- `target_indirect_force_magnitude` 設力道。比較圖片版本或 caption 時，請固定 seed 和實驗條件，並檢查箭頭預覽確實指到同一顆球。
- 初步驗收先確認球有實際接觸，再看目標球是否在接觸之後沿指定方向運動。兩個 CSV 代表兩次獨立的單目標推論。
