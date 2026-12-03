# dominoRepair：骨牌外觀修復與兩回合物件記憶

以原作者（Goal Force）官方骨牌場景為起點，處理兩個問題：

1. **單回合外觀修復**：Goal Force 能生成正確的連鎖倒塌，但倒下的骨牌有時會糊掉、變形或消失。目標是修好外觀，同時保住倒塌順序與姿態。
2. **兩回合物件記憶**：第一回合推倒 A 組、停穩後第二回合推 B 組。目標是讓 A 組維持倒下、外觀完整，且 B 組操作成功。

計劃書：[`docs/research_plan.md`](docs/research_plan.md)

## 目前結果（摘要）

### 子題 1（[`experiments/01_official_repair`](experiments/01_official_repair/README.md)）
在原作者公開的兩支骨牌結果上比較 6 種修復（同一份 SAM2 追蹤、同一個修復遮罩、同一個 seed）：
- **只給參考圖不夠**：`fixed_ref`／`pose_ref`（VACE + 參考圖）會沿用原本的錯誤結構，ball_push 上甚至比原版更差。
- **逐幀幾何提示是關鍵**：`pose_hint`（依姿態變形的正面貼圖當 VACE 提示）在 domino_push 上把靜止後壞掉的骨牌降到 0、倒下順序 τ = 1、倒下區點數最高；
  在 ball_push 上外觀與動作保真之間有取捨（先驗三個版本各有優劣，見 01 README），還沒有一個版本在所有指標都最好。
- 修復前必須先確定「哪些骨牌真的壞了」：密集倒下的骨牌會讓 SAM2 遮罩短暫跳動，需要用「持續性」判斷，否則會修到本來沒問題的骨牌。
- 持續性先驗要考慮狀態：倒下途中壞掉的骨牌要固定成「倒下」姿態（沒有就借鄰居），不能固定成倒下前的直立姿態。

### 子題 2（[`experiments/02_two_turn`](experiments/02_two_turn/README.md)）
同一個第一回合，比較 4 種第二回合做法：
- **第一回合的小瑕疵會在第二回合被放大**成憑空出現的骨牌。
- **先修再接續（M3）最好**：憑空出現的骨牌色像素比「只用最後一幀」少 60%，A 組不會自己移動或變形，B 組沒有骨牌消失。
- 狀態鎖（M4）對 M1 有效、對 M3 沒有額外效果；事後重畫 A 組（M2）有貼圖污染的失敗案例。
- 限制：單一 seed／場景（16 GB GPU 上 Goal Force 每支 52 分鐘）。

## 資料夾結構

```
dominoRepair/
├── README.md        本檔
├── docs/            計劃書
├── data/            原作者公開的 Goal Force 骨牌結果影片
├── tools/           追蹤、評分、修復、兩回合工具（見下表）
├── scripts/         下載權重、跑 Goal Force、各子題全流程
└── experiments/     01_official_repair/、02_two_turn/、03_own_goalforce/
```

| 工具 | 用途 |
|---|---|
| `tools/track.py` | SAM2：第 0 幀自動找出每張骨牌，傳播到整支影片 |
| `tools/evaluate.py` | 每張骨牌的倒下／停住／變形／消失狀態與子題 1 指標 |
| `tools/repair.py` | 修復方法 `inpaint_only / fixed_ref / pose_ref / pose_hint / paste / paste_vace`（VACE-1.3B） |
| `tools/twoturn.py` | 第二回合輸入、狀態鎖（M4）、子題 2 指標 |
| `tools/synth_test.py` | 已知幾何的合成倒下場景（不需 GPU 的單元測試） |
| `tools/summarize.py` | 結果表格 + 縮圖 |

## 環境
共用 `setup/install.sh`，另外：
- `bash dominoRepair/scripts/download_weights.sh`：從 HuggingFace 下載 Wan2.2-A14B、Wan2.1-T2V-1.3B（T5/VAE）、Wan2.1-VACE-1.3B 到 `goal-force/models/`（匿名下載，DiffSynth 預設的 ModelScope 在台灣很慢）。
- SAM2：`SAM2_BUILD_CUDA=0 goal-force/venv/bin/pip install --no-build-isolation git+https://github.com/facebookresearch/sam2.git opencv-python-headless imageio imageio-ffmpeg`，
  權重放 `goal-force/models/sam2/sam2.1_hiera_large.pt`。
- 測試環境：RTX 4070 Ti SUPER 16 GB、RAM 123 GB。Goal Force 用 `VRAM_LIMIT_GB=8`，每支 81 幀約 52 分鐘；VACE-1.3B 修復 65 幀約 7 分鐘。

## 重現
```bash
bash dominoRepair/scripts/run_topic1.sh <影片.mp4> <輸出資料夾> [方法...]      # 子題 1
bash dominoRepair/scripts/run_goalforce.sh <輸出資料夾> "<seeds>" <csv>...     # Goal Force
bash dominoRepair/scripts/run_topic2.sh <exp_dir> <第一回合.mp4> <第一回合 tracks>  # 子題 2
```
