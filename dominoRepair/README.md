# dominoRepair：骨牌外觀修復與兩回合物件記憶

以原作者（Goal Force）官方骨牌場景為起點，處理兩個問題：

1. **單回合外觀修復**：Goal Force 能生成正確的連鎖倒塌，但倒下的骨牌有時會糊掉、變形或消失。目標是修好外觀，同時保住倒塌順序與姿態。
2. **兩回合物件記憶**：第一回合推倒 A 組、停穩後第二回合推 B 組。目標是讓 A 組維持倒下、外觀完整，且 B 組操作成功。

計劃書：[`docs/research_plan.md`](docs/research_plan.md)

## 目前結果（摘要）

> 第一版（v1）的子題 1 結論在人工看過影片後被推翻（指標變好、畫面變差），v1 保留在 `01_official_repair` 作為失敗紀錄。
> 以下是 v2。所有對照影片／圖在 `review/`（`python tools/make_review.py` 重新產生）。

### 子題 1：單回合外觀修復（[`05_fix_v2`](experiments/05_fix_v2/README.md)、[`04_degrade_bench`](experiments/04_degrade_bench/README.md)）
- **先確定哪裡真的壞了**：鏡頭固定，所以用像素判斷「靜止」與「靜止後又改變」，遮罩只決定看哪裡（`tools/detect.py`）。
  `ball_push` 從 v1 的 5 張誤判降到 0 張（輸出和原版逐位元相同）；`domino_push` 只標出那張變成方塊的骨牌。
- **靜止後才壞掉 → anchor**：沿用靜止那一幀的像素。有真值的基準上（模糊／融化／消失／點數抹掉）區域 PSNR 從 17.4 → 31.0 dB；
  VACE（給參考圖或純 inpaint）只有 17–18 dB——給參考圖會沿用壞掉的結構，純 inpaint 會生出「合理但不是原本那張」的骨牌。
- **倒下過程中就變形 → transplant + VACE**：挖掉壞骨牌，用其他幀露出來的真實背景補，搬來鄰居骨牌整段倒下過程的真實像素，
  只把從沒露出來的背景和接縫交給 VACE。`domino_push` 修完後偵測不到瑕疵、倒下順序 τ = 1。
- 追蹤失敗（遮罩併成一排）時選擇不修，避免修壞。

### 子題 2：兩回合物件記憶（[`02_two_turn`](experiments/02_two_turn/README.md)）
- **第一回合的小瑕疵會在第二回合被放大**（M1：像臉的方塊一直留著，還有憑空飛出的骨牌）。
- **用 v2 把第一回合修好再接續（M3v2）最好**：第二回合沒有憑空出現的骨牌（憑空像素 6194 → −481），A 組不動、不變形，B 組沒有消失。
- 事後修復（狀態鎖、重畫、v2 fix）能讓 A 組不動，但移不掉第二回合憑空長出來的物件。
- 限制：單一 seed／場景（16 GB GPU 上 Goal Force 每支 52 分鐘）；`domino_push` 只有一張真的變形骨牌。

## 資料夾結構

```
dominoRepair/
├── README.md        本檔
├── docs/            計劃書
├── data/            原作者公開的 Goal Force 骨牌結果影片
├── tools/           追蹤、評分、修復、兩回合工具（見下表）
├── scripts/         下載權重、跑 Goal Force、各子題全流程
├── experiments/     01_official_repair/（v1，失敗紀錄）、02_two_turn/、03_own_goalforce/、04_degrade_bench/、05_fix_v2/
└── review/          人工檢查用的對照圖（.jpg 進 git；.mp4 用 tools/make_review.py 產生）
```

| 工具 | 用途 |
|---|---|
| `tools/track.py` | SAM2：第 0 幀自動找出每張骨牌，傳播到整支影片 |
| `tools/detect.py` | **v2 瑕疵偵測**：像素證據判斷靜止、靜止後改變（`post_rest`）、形狀不像剛體（`shape`） |
| `tools/fix.py` | **v2 修復**：`anchor`（靜止後瑕疵）、`transplant` / `transplant_vace`（形狀瑕疵）；沒瑕疵就原檔照抄 |
| `tools/degrade.py`、`tools/bench_eval.py`、`tools/bench_summary.py` | 有真值的瑕疵基準：加失真、和原版比、整理表格 |
| `tools/make_review.py` | 人工檢查用的並排對照影片／放大影片／關鍵幀圖 |
| `tools/evaluate.py` | 每張骨牌的倒下／停住／變形／消失狀態、倒下順序與終態一致性 |
| `tools/twoturn.py` | 第二回合輸入、狀態鎖（M4）、子題 2 指標 |
| `tools/repair.py` | v1 修復方法（`fixed_ref / pose_ref / pose_hint / paste / paste_vace / inpaint_only`），保留作對照 |
| `tools/synth_test.py`、`tools/summarize.py` | v1 的合成測試場景、結果表格 |

## 環境
共用 `setup/install.sh`，另外：
- `bash dominoRepair/scripts/download_weights.sh`：從 HuggingFace 下載 Wan2.2-A14B、Wan2.1-T2V-1.3B（T5/VAE）、Wan2.1-VACE-1.3B 到 `goal-force/models/`（匿名下載，DiffSynth 預設的 ModelScope 在台灣很慢）。
- SAM2：`SAM2_BUILD_CUDA=0 goal-force/venv/bin/pip install --no-build-isolation git+https://github.com/facebookresearch/sam2.git opencv-python-headless imageio imageio-ffmpeg`，
  權重放 `goal-force/models/sam2/sam2.1_hiera_large.pt`。
- 測試環境：RTX 4070 Ti SUPER 16 GB、RAM 123 GB。Goal Force 用 `VRAM_LIMIT_GB=8`，每支 81 幀約 52 分鐘；VACE-1.3B 修復 65 幀約 7 分鐘；`anchor` / `transplant` 在 CPU 上約 4 秒。

## 重現
```bash
bash dominoRepair/scripts/run_v2.sh                                              # 子題 1 v2（官方影片）+ 子題 2 事後修復
bash dominoRepair/scripts/run_bench.sh <orig.mp4> <orig_tracks.npz> <out_dir>    # 有真值的瑕疵基準
bash dominoRepair/scripts/run_v2_turn2.sh <修復後的第一回合.mp4>                  # 子題 2 M3v2（Goal Force 第二回合）
bash dominoRepair/scripts/run_goalforce.sh <輸出資料夾> "<seeds>" <csv>...        # Goal Force
python dominoRepair/tools/make_review.py                                         # 對照影片／圖 → dominoRepair/review/
```
