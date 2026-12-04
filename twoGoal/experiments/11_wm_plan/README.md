# 11 用「Goal Force 校正版 world model」規劃（2026-12-04）

**問題**：回到原始計劃書（`docs/proposal.md`）的題目。
- 先用 world model 規劃、再用 Goal Force 生成；**規劃完全不用 Goal Force**。
- 換 B 的箭頭（配對），規劃和影片會不會跟著變？
- caption 到底有沒有用？

**為什麼要新的 world model**：07、09、10 的模擬器模擬的是真實撞球，但 Goal Force 不照真實物理演（不碰邊、第二段碰撞傳不出去）。所以這次用現有影片的追蹤結果，學「Goal Force 的物理」。

## 流程

```
現有 53 支直接力影片 → 追蹤三顆球（wm/track_videos.py）→ 量出 Goal Force 的規則（wm/analyze.py）
  → GF-WM（wm/gfwm.py）：輸入「推的方向 + caption」，用 Monte Carlo 預測成功機率
  → 檢查 GF-WM 準不準（wm/validate.py）
  → 用 GF-WM 替 8 個場景規劃（plan.py）：你原本的箭頭（main）＋只換 B 的箭頭（pair）
  → Goal Force 生成影片（run_wm.sh）
另外：caption 對照（caption_ablation/）
```

## 1. 量到的 Goal Force 規則（`wm/analyze.py`，53 支直接力影片）

| 規則 | 量到的 | 真實物理 |
|---|---|---|
| 母球照推的方向走 | 誤差中位數 3°（平均 9°） | 一樣 |
| **吸附**：照幾何會錯過 A 的推法，母球還是會轉彎去撞 A | 10 支裡 5 支（例如 pool8 推 15°，A 在 329°，母球轉了約 35°） | 不會 |
| A 被撞後拿到的速度 / 母球碰前速度 | 中位數 0.43，和切球角幾乎無關 | 正面約 0.97，切越薄越小 |
| **A 的方向跟著 caption 寫的方向走** | 和 caption 的方向詞在 45° 內 74%（誤差中位數 19°） | 物理的連心線方向只有 53%（30°） |
| **B 的方向也跟著 caption** | 45° 內 68%（誤差中位數 23°） | — |
| A 被撞後滾多遠 | 中位數 312 px（p25 177、p75 519） | 依力道 |
| 母球碰 A 後滾多遠 | 中位數 210 px | 依切球角 |

**最重要的發現**：推的方向決定「母球撞不撞得到 A」，**A、B 往哪走主要由 caption 決定**。所以規劃的動作應該是「推的方向 + caption」。

## 2. GF-WM（`wm/gfwm.py`）

把上面的規則加上不確定性，每個動作取樣 300–2000 次，算出：
- p_seq：順序對（母球先碰 A，之後 B 被撞）＝你的定義；
- p_full：順序對，而且 A、B 方向都在目標 45° 內＝原始計劃書的雙目標成功。

**準不準**（`wm/validate.py` → `wm/results/validate.md`）：用 53 支影片的實際成敗檢查（你看過的用你的判斷）。

| world model | 預測影片成敗的 AUC | 準確率 |
|---|---|---|
| **GF-WM** | **0.70** | 0.58 |
| 07 的模擬器（真實物理） | 0.59 | 0.49 |

注意：GF-WM 的參數是從同一批 53 支影片量出來的，這是訓練集上的表現。參數是全部場景共用的中位數，不是每個場景各調一次；真正的檢驗是這次新跑的影片。

## 3. 規劃（`plan.py` → `plans.md`、`plans.json`）

- 動作：推的方向每 1°。
- caption：**直接寫你的目標方向**（07、10 寫的是模擬器的結果）；打法照你的設計（pool1–4 開侖、pool5–8 接力）。
  - 一開始讓規劃器自己選打法，它幾乎都選開侖。這是 GF-WM 的偏差（開侖 caption 多一條「母球轉向 B」的路），所以改成固定。
- 目標：p_full 最大，同分看 p_seq。
- 力道沿用 07 B2v2（大多 400；06 已知力道幾乎沒作用）。
- 配對（pair）：A 的箭頭不變，B 換成 8 個方向詞裡和原本至少差 90°、GF-WM 預測最做得到的方向。

**結果**：
- pool1、pool3 預測幾乎做不到（p_full ≈ 0），其他 0.19–0.43。
- **換 B 的箭頭時，推法幾乎不變（0–4°），變的是 caption。** 在 GF-WM 裡，B 的方向主要由 caption 決定，所以 world model 的答案是「第二支箭頭改變的是 caption，不是第一步的推法」。影片會檢驗這件事。

## 4. 影片（seed 0，存第 20 步預覽）

| 批次 | 內容 | 支數 | 輸出 |
|---|---|---|---|
| caption 對照 | pool2 46°、pool7 131°、pool8 15°（10 的成功推法），caption 換成通用描述「…hits the A ball, and then the B ball is hit.」。對照組就是 10 的原影片（S10、S11、S12） | 3 | `caption_ablation/outputs/` |
| main | 8 個場景，你原本的箭頭，GF-WM 的推法 + 寫你目標方向的 caption | 8 | `outputs/main/` |
| pair | pool7、pool5、pool4、pool2，只換 B 的箭頭 | 4 | `outputs/pair/` |

### 結果：caption 對照（17:20 跑完，自動判斷，待你確認）

推法、力道、seed 都和 10 的原影片一樣，只差 caption。

| 場景（推法） | 10 原影片（caption 寫方向） | 通用 caption | 和原影片的像素差 |
|---|---|---|---|
| pool2（46°） | 成功（S12）：A 19°，B 動 35 px | **B 沒動**：紅球被撞後往右滾走 | 2.3 |
| pool7（131°） | 成功（S10）：A 162°，B 動 33 px | **B 沒動**：A 只動 38 px，母球在畫面裡消失 | 2.8 |
| pool8（15°） | 成功（S11）：A 228°，B 動 199 px | **B 沒動**：A 照推的方向走（12°），之後紅球消失 | 10.0 |

影格：`results/caption_ablation_strip.jpg`（每列一個場景，5 張等間隔的影格）。

**結論**：3/3 → 0/3。母球三支都有碰到 A，但 caption 沒寫方向時，B 一次都沒被撞到。
- 「B 會被撞」這件事幾乎全靠 caption，推法只負責讓母球碰到 A。
- pool8 最明顯：原本 caption 寫「紅球往左下」，A 就往 228° 走，去撞 B；通用 caption 下 A 照推的方向（12°）走，離 B 越來越遠。
- 這和 GF-WM 量到的規則一致（A、B 的方向跟著 caption），也說明 07、10 的成功不只是推法的功勞。
- 前提：每個場景只有 1 個 seed。像素差 2.3–2.8 和換 seed 的差不多（3.8），所以影片整體很像，只是「第二顆球被撞」這段沒出現。

### 結果：main、pair

跑完後補上。

## 檔案
- `wm/track_videos.py`、`wm/analyze.py`、`wm/gfwm.py`、`wm/validate.py`、`wm/results/`
- `plan.py`、`plans.md`、`plans.json`、`data/`（CSV、圖片）
- `run_wm.sh`、`caption_ablation/run.sh`、`queue.log`
