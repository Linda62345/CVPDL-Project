# 實驗 17：goal force + prompt 一起規劃，邊跑邊學

> 期末報告裡的名稱：**Ours / twoGoal**（the full method）。

**目標**：給一張撞球照片和使用者想要的兩個方向，讓 Goal Force 生成「母球撞 A、A（或母球）再撞 B」的影片，而且 A、B 大致往使用者要的方向走。

**做法概要**：只給 Goal Force 一支 goal force 箭頭，加在 A 上，再配一句 prompt。程式分兩部分：
1. **規劃**：在生成之前，算出哪些 A 方向是物理上撞得出來、而且最可能讓 B 被撞到的。
2. **邊跑邊學**：每生成一支影片，就用 automatic verifier 的結果更新估計，決定下一支要用哪個方向、哪個 prompt。

## 1. 輸入和輸出
- **Input**：
  - 照片上三顆球的位置：母球 C、A、B。
  - 使用者要的兩個方向 θA、θB：使用者決定誰撞誰、走哪條路徑，在照片平面上換算成 A、B 該走的方向。角度 0° = 右、90° = 上，逆時針。
- **Output**：每支影片給 Goal Force 的兩樣東西：
  - 加在 A 上的 goal force 方向 θ（力道固定 400）。母球和 B 都不給力。
  - prompt：P1–P4 其中一種（見第 4 節）。
- **場景類型**：
  - **接力（chain）**：母球 → A → B，A 去撞 B（pool7、pool6b、pool8）。
  - **開侖（carom）**：母球撞 A 之後偏開，母球自己再撞 B（pool1、pool2、pool4、pool5）。
  - **撞邊（bank shot）**：A 碰一次桌邊再撞 B（pool3）。

## 2. 規劃（`plan17.py`，生成前算一次）
### 2.1 列出母球推法的候選名單（learned planner）
母球的推法分成 360 個方向 × 10 種力道，共 3600 種。力道是「母球自己會滾多遠」，從 80 到 1500 px 等比分成 10 種。先用兩個事先訓練好的 neural network 挑候選。

**Training data（2D billiards simulator）**：全部是程式自己產生的模擬資料，沒有用照片或影片。唯一來自真實影片的是減速度：用 Goal Force direct force 影片 tracking 母球，取減速度的 median。
- **隨機場景**：832×480 的畫面，球半徑 14–48 px（涵蓋 8 張照片的範圍），母球、A、B 隨機擺放，互不重疊。共約 36,000 個場景，其中 1,000 個留作測試、不參與訓練。
- **模擬**：每個場景把 3600 種推法全部模擬一次。
  - 物理：constant deceleration 50.77 px/s²、elastic collision、畫面邊框當桌邊。
  - 每種推法記錄四樣：
    - 是否**有效**：母球先撞 A、A 比 B 先被撞、B 在影片長度（5.4 秒）內被撞、B 被撞之前碰邊 ≤ 2 次；
    - 碰邊次數；
    - A 被撞出去的方向；
    - B 被撞出去的方向。
- 這些模擬結果就是兩個 network 的標準答案。

**Network 1：forward model（學「推下去會發生什麼」）**
- **Input**：
  - scene features：三顆球的位置、半徑、兩兩之間的方向和距離；
  - 一種推法：方向相對於「母球 → A」連線的角度，用 48 階 Fourier features 表示，加上絕對方向和力道。
- **Architecture**：5 層 MLP（width 512）。
- **Output**：有效的機率、碰邊 0/1/2 次的機率、A 的方向、B 的方向。
- **loss** = 有效的 binary cross-entropy ＋（只算有效的推法）碰邊次數的 cross-entropy ＋ 5 × (1 − cos A direction error) ＋ 5 × (1 − cos B direction error)。
- **Training**：每個 batch 1024 筆，一半從有效的推法抽、一半隨機抽（有效的推法很少，這樣才學得到）。AdamW，learning rate 1e-3（one-cycle），60k 步。
- **Test**：有效與否的 AUC 0.997；A direction error 的 median 2.0°，B 方向 6.9°。

**Network 2：inverse model（直接從目標猜推法）**
- **Input**：scene features + 兩個目標方向 θA、θB。
- **Architecture**：4 層 MLP（width 1024）。
- **Output**：3600 種推法的 probability distribution，和「這組目標做得到」的機率。
- **訓練用的目標**：
  - 70% 從某個有效推法實際的 A、B 方向加 5° noise（做得到的目標）；
  - 30% 完全隨機（大多做不到）。
- **good set G**：A、B 方向都在目標 15° 以內的有效推法。如果有不碰邊的，就只留不碰邊的；沒有的話，留碰邊 1 次的；再沒有，才留碰邊 2 次的。
- **loss** = 「做得到」的 binary cross-entropy − log P(推法落在 G 裡)。
  - 同一組目標常常有好幾種推法都可以達成，所以不硬選一個標準答案，只要求機率總和集中在 G 裡；分布可以有多個峰。
- **Training**：每個 batch 256 筆，AdamW，learning rate 1e-3（one-cycle），80k 步。只用 CPU，資料加訓練大約 2.4 小時。
- **Test**：
  - 「做得到」判斷 AUC 0.987；
  - 取機率最高的前 20 種推法，再交給 simulator 驗證，91% 的查詢找得到正確推法；前 50 種則是 98%。

**在這個實驗怎麼用**
- inverse model 讀「照片上的球位置 + 使用者的 θA、θB」，取機率最高的前 200 種推法。
- forward model 預測 3600 種推法的結果，把它預測「有效、而且不碰邊」的推法也加進來。

兩份合起來就是候選名單。這一步只是縮小範圍：network 有誤差，而且訓練時允許碰邊 2 次，所以名單裡還是可能有會碰邊的推法，下一步要用幾何重新檢查。

### 2.2 幾何檢查
名單裡每個推法用幾何重算：
- **A 方向**：母球撞到 A 的那一刻，A 沿兩顆球中心的連線被推出去。
- **B 方向**：撞 B 的球（接力是 A、開侖是撞完的母球）沿直線碰到 B 的那一刻，B 沿兩顆球中心的連線被推出去。

只留下符合以下條件的推法：
- 母球**直接**撞到 A，中間不碰邊；
- 接力、開侖：撞 B 的球直線碰得到 B，**不碰邊**；
- 撞邊（pool3）：A **碰邊一次**再碰到 B。程式用畫面邊框代替桌邊，只用來排序；實際在哪裡反彈，交給 Goal Force 決定。

母球的推法只用來確認「這個 A 方向撞得出來」，不會給 Goal Force。

### 2.3 θ 的候選範圍
- 第 2.2 步留下的每個推法都會給出一個 A 方向，各自 ±30°（每 1° 一個）就是 θ 的候選。
- pool8、pool1：母球直接撞 A 的話，B 怎樣都碰不到，所以 θ 不限制（0°–359° 都可以），盡量試。

### 2.4 每個 θ 的成功機率（把 Goal Force 的誤差算進去）
Goal Force 不會完全照給的方向走（見第 3 節），所以每個 θ 都模擬「A 實際的方向 = θ + 偏差 + random noise N(0, σ)」，抽 400 次，算「B 被對的球撞到」的比例。規劃時挑的不只是最準的方向，而是「A 偏一點，B 還是會被撞到」的方向。

## 3. Goal Force 的 direction error（`noise17.py`）
- **怎麼量**：拿之前所有加在 A 上的 goal force 影片，用 tracking 量出「A 實際走的方向 − 給的 goal force 方向」。
- **結果**：standard deviation σ ≈ 41°（21 支影片）。也就是說，同樣給 180°，A 實際可能走 140°–220°。
- **不偷看答案**：每個場景的 σ 只用**其他場景**的影片估計（leave-one-scene-out, LOSO），而且只用 tracking，不用使用者的成敗判斷。

## 4. prompt
每個場景有一句基本的描述，照類型寫：
- 接力：「A moves … and hits B」；
- 開侖：「Then the cue ball glances off and hits B」；
- 撞邊：「bounces off the cushion, and hits B」。

句子裡 A、B 的方向詞跟著規劃的方向。P1–P4 的差別在有沒有加「等待句」：

| 代號 | 寫法 | 想解決的問題 |
|---|---|---|
| P1 | 加「The {母球} rolls toward the {A}, and the {A} stays still until the {母球} reaches it.」 | A 在母球撞到之前就先動 |
| P2 | P1 ＋「The cue stick pushes the {母球} hard, and the {母球} starts rolling right away.」 | 母球不動 |
| P3 | P1 ＋「The {B} stays still until the {撞 B 的球} reaches it.」 | B 在被撞到之前就先動 |
| P4 | 不加等待句 | 對照組 |

## 5. Online learning（邊跑邊學）（`bo17.py`）
只用 tracking 和 automatic verifier；使用者的成敗標記只拿來最後評估。

**automatic verifier**：tracking 三顆球每一格的位置，找出每顆球什麼時候開始動、有沒有碰到。判斷：
- **順序成功（y = 1）**：母球先動 → 撞到 A → A 才動 → B 被對的球撞到才動。
- **y = 0**：順序不對、A 提早動、B 提早動，或在第 30 步被停掉。

### 5.1 每支影片怎麼選方向和 prompt
1. **可以選的組合**：第 2.3 步的每個 θ，各配 4 種 prompt。
2. **每個 (θ, prompt) 的預估成功機率** = 三部分相加：
   - 物理的成功機率：第 2.4 步，用目前學到的偏差 b 和誤差 σ 算；
   - prompt 的效果 δp：這種 prompt 在**其他場景**的表現比預期好或差多少；
   - 這個場景已經跑過的結果：用 Gaussian process 記錄，成功過的 (θ, prompt) 附近調高、失敗過的附近調低。
3. **Thompson sampling**：每個組合依「預估成功機率」和「還有多不確定」抽一個值，選最高的。還不確定的組合偶爾也會被選到，所以會一邊試新的、一邊利用已知好的。
   - 只從「物理 + prompt 的成功機率 ≥ 最高值的一半」的組合裡選；
   - 分數 = sampled value − 0.1 × max(A 誤差, B 誤差) / 180，所以差不多好的時候，選離使用者箭頭比較近的。
4. **實際給 Goal Force 的方向 = θ − b**：先把學到的偏差扣掉。

### 5.2 每支跑完怎麼更新
每支影片會得到兩個量：tracking 量到的 A 實際方向，和 automatic verifier 的 y。

| 更新什麼 | 怎麼更新 | 用在哪裡 |
|---|---|---|
| 這個場景的方向偏差 b | Bayesian shrinkage：b = Σ誤差 / (n + σ²/τ²)，τ = 15°（σ ≈ 41° 時就是 Σ誤差 / (n + 7.5)）。只用這個場景的影片 | 下一支給 Goal Force 的方向減掉 b；物理成功機率用新的 b 重算 |
| 誤差大小 σ | 把新跑出來的影片加進去重新估計，一樣只用其他場景的影片 | 物理成功機率（σ 再加上 b 本身的 uncertainty） |
| 這個場景的成功估計 | Gaussian process。kernel = 整個場景 0.12² ＋ 同一個 prompt 0.06² ＋ 同一個 prompt 且角度相近 0.06²·RBF(10°)；observation noise 0.2 | 下一輪這個場景選哪一組 |
| prompt 的效果 δp（所有場景共用） | δp = 這個 prompt 在**其他場景**的「y − 預估成功機率」加總 ÷ (支數 + 4) | 所有場景選 prompt |

**為什麼偏差只修正一小部分**：σ ≈ 41° 的誤差大多是隨機的。如果偏 20° 就整個補 20°，常常會補過頭，變成在追 random noise。收縮之後，一支影片只修正約 12%，要很多支都往同一邊偏，b 才會真的變大。

**例子（pool7）**：第 1 支失敗，A 實際偏了 +20°：
- b ≈ 20 / 7.5 ≈ +2.7°，下一支給 Goal Force 的方向少 2.7°。如果連續 4 支都偏 +40°，b 大約是 +14°。
- 「θ 附近 ±10°、同一個 prompt」的成功估計調低，整個場景也稍微調低，所以下一輪比較可能換 prompt 或換角度。
- 其他場景跑完後，例如 P2 在 pool4 成功了，pool7 選到 P2 的機會就會提高。

## 6. 生成和提早停止
- 模型：Goal Force（Wan2.2-I2V-A14B + ControlNet），每支影片固定一個 random seed。
- **第 30 步先看預覽**（`check17.py`），以下情況直接停掉，不跑完整支，省時間：
  - 分數 < 2.5 而且順序不對；
  - A 提早動：A 開始動的時候，母球離 A 還有超過 4 個球半徑，或母球根本沒動；
  - B 提早動：B 開始動的時候，會撞它的球都離它超過 8 個球半徑。

## 7. 規模
8 個場景輪流跑（pool7、pool4、pool6b、pool5、pool8、pool2、pool1、pool3）。每輪每個場景 1 支，共 4 輪、32 支。

## 8. 檔案
- 程式：`noise17.py`（量 direction error）、`plan17.py`（規劃）、`bo17.py`（邊跑邊學；`--dry` 只印出第一輪會選什麼）、`check17.py`（第 30 步檢查）、`gpu_server.sh`（生成）。
- 規劃用的兩個 network：`../10_learned_planner/ckpt/`。
- `preview17.py` → `previews/<場景>_input.jpg`、`previews/all_input.jpg`：
  - 黃色虛線 = 使用者的 θA、θB；
  - 青色扇形 = θ 的候選範圍；
  - 紅色箭頭 = 第一輪給的 goal force；
  - 白線 = 規劃的路徑；
  - 橘色箭頭 = 規劃的 B 方向。
- 結果：`results/summary17.md`、`results/bo17_trials.jsonl`、`results/bo17_dirs.jsonl`。
- verifier 省下的 GPU 時間：`python timing17.py` → `results/timing17.md`（讀 `outputs/*/*/timings.jsonl`）。

### 8.1 用到其他實驗的程式
實驗 17 沒有重寫已經在前面實驗做好、驗證過的部分，直接 import，所以前後實驗的 tracking、caption、模擬器都是同一套，結果可以互相比較。要跑 17，下面這些資料夾都要在。

| 來源 | 用到的東西 | 為什麼用 |
|---|---|---|
| `../10_learned_planner/` | `models.py`（`Policy` = inverse model、`WorldModel` = forward model）、`gen_data.py`（2D billiards simulator）、`ckpt/policy.pt`、`ckpt/world.pt` | 2.1 節的兩個 network 就是實驗 10 訓練的；simulator 用來驗證 network 挑出的推法。`ckpt/` 不在 git 裡，要另外拿。 |
| `../16_stagewise_gf/` | `seg.py`（場景座標、tracking、方向、提早動檢查）、`analyze.py`（`b_done`：B 有沒有被撞到） | 8 個場景的球位置和 automatic verifier 的判斷沿用 16，不另寫一份。 |
| `../15_physics_gf_step30/` | `physics.py`（`caption_for`、`nearest_word`） | 4 節的 prompt 用 15 的 caption 寫法（方向轉成文字）。 |
| `../08_verify_loop/` | `verifier.py`（`track_multi`、`onset`，由 `seg.py` 呼叫） | 三顆球的 tracking 和「什麼時候開始動」都是 08 的 verifier。 |
| `../01_baseline/` | `make_inputs.py`（`draw_arrow`、`draw_dashed`） | 只有 `preview17.py` 畫預覽圖用。 |
| `../../../setup/goal-force.patch` | `--job_queue`（工作檔裡設 `preview_steps=[30]`、`mode=check`）、`--delay_goal` | `gpu_server.sh` 讓模型只載入一次、從 `queue/` 依序拿工作，並在第 30 步存預覽給 `check17.py` 判斷要不要提早停。要先用 `setup/install.sh` 套 patch。 |

## 9. 使用者標記（`results/user_labels.json`）
1 = 成功、0.5 = 幾乎成功、0 = 失敗。只用來評估，不給邊跑邊學用。

| 影片 | 標記 | 備註 |
|---|---|---|
| g1_pool1 | 1 | |
| g2_pool2 | 1 | 後面 B 被撞到後有點消失，仍算成功 |
| g1_pool8 | 1 | |
| g2_pool8 | 1 | |
| g1_pool4 | 1 | 最後 B 有點小小偷跑，可能是照片不清楚；原本標 0.5（幾乎成功），12/20 使用者決定算成功 |
| g3_pool8 | 1 | |
| g4_pool8 | 1 | |
| g3_pool1 | 1 | |
| g4_pool1 | 1 | |
| g4_pool6b | 0 | 自動判成功，使用者判失敗 |
| g3_pool5 | 0 | |
| g4_pool5 | 0 | |
| g4_pool2 | 0 | |
| g2_pool4 | 0 | 跑完、自動判失敗 |

自動判成功的 10 支都看過了；沒有列出的（第 30 步停掉的 18 支）算 0。
