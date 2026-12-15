# 07 用 Goal Force 自己只重畫壞掉的時空區域（masked regeneration）

完整的嘗試過程（包含之前失敗的 13 種方法）在 [`../../METHODS_LOG.md`](../../METHODS_LOG.md)。

## 想法
`05_fix_v2` 的結論是：抄像素補不出從來沒拍到的區域，小生成模型（VACE-1.3B）畫不好這個場景的骨牌。
會畫這個場景的只有 Goal Force 本身（Wan2.2-I2V-A14B + ControlNet）。所以：

- 去噪的每一步，把**遮罩外**的 latent 換成「原影片 + 同等噪聲」→ 遮罩外和原影片一致（物件記憶保留）。
- **遮罩內**由 Goal Force 依周圍的畫面重新生成（flow matching 版的 RePaint／blended latent diffusion）。
- 生成結果只貼回遮罩內（邊緣羽化），遮罩外用原影片的像素。

## 做法
1. `tools/regen.py mask`：決定要重畫的時空區域（latent 空間 `[21, 60, 104]`）。
   - 手動：`--box x0 y0 x1 y1 --start F`。
   - 自動：`--tracks t.npz --video v.mp4`，由 `detect.py` 的結果決定（被標記的骨牌和同時在倒的骨牌，從瑕疵開始前 8 幀起掃過的範圍）。
   - 加 `--video` 會只保留框內「原影片有變化」的像素，一直靜止的骨牌和桌面鎖住。
2. Goal Force 加 `--repaint_video --repaint_mask`（改動在 `setup/goal-force.patch`，不給參數時行為不變）：
   `GF_EXTRA="--repaint_video <原影片> --repaint_mask <mask.npy> --repaint_tag <名稱>" bash scripts/run_goalforce.sh <out> "<seeds>" <csv>`
3. `scripts/run_regen.sh`：合成（`regen.py composite`）→ 追蹤 → 偵測。

每支 81 幀、50 步，RTX 4070 Ti SUPER 16 GB 上約 52 分鐘（和一般生成一樣）。

## 結果：gallery `domino_push`（彎道末端憑空長出大方塊）

輸入條件：`inputs/domino_push.csv`（依 gallery 縮圖重建，不是原作者的 CSV）。原影片是 gallery 的 81 幀版（前 16 幀有箭頭，合成後去掉）。
下表的幀數是去掉前 16 幀後的索引。全部人工逐幀放大檢查。

| 名稱 | 遮罩 | seed | 方塊 | 和周圍接得上 | 備註 |
|---|---|---|---|---|---|
| regenA | 框 x592–808 y224–408，第 17 幀起（5.7%） | 0 | 沒有 | △ | 波一進框就變慢；後排靜止骨牌點數被改 |
| regenA | 同上 | 1 | 沒有 | ○ | 第 22–26 幀倒太快、糊；終態自然 |
| regenB | 同框，只留有變化的像素（2.6%） | 0 | 沒有 | △ | 和 regenA seed 0 幾乎一樣，後排較穩定 |
| regenC | 同 B，第 25 幀起（2.1%） | 0 | 沒有 | ✗ | 第 24→25 幀已經在倒的骨牌站回去 |
| regenC | 同上 | 1 | **沒有** | **○** | **目前最好**：前 24 幀和原版逐像素相同，之後沿彎道倒成扇形、終態穩定；第 24→25 幀最後 5 張一幀內倒下；**連鎖停在彎道、後排沒倒（不合理，見 METHODS_LOG 方法 24）** |
| regenD | 自動遮罩（x512–776 y264–416，第 21 幀起，3.4%） | 2 | **又長出一張正面骨牌** | ✗ | 波往回退；`06_resample` 的 seed 2 也在同位置長出同樣的東西 |

- **6 次都沒有原本的大方塊**，框的邊界沒有接縫；遮罩外和原影片平均只差 0.2 灰階（重新編碼的誤差）。
- **但成功率約 1/3**：seed 1 兩次都好，seed 0 三次都「接不上」，seed 2 長出新物件。目前要靠人工挑 seed。
- 「接不上」的原因：遮罩內的大結構在去噪前期（σ > 0.9）就決定了，那時遮罩外幾乎全是噪聲，模型看不清楚周圍。
- 可以自動篩掉「接不上」的指標：重畫開始後 4 幀的畫面變化量 ÷ 開始前 4 幀的變化量（regenC seed 0 = 0.12，seed 1 = 1.07）。

對照：`dominoRepair/review/進度_局部重畫_第4輪{.jpg,_放大.mp4,_全畫面.mp4}`（regenC seed 1）。

## 連鎖卡在彎道 → 讓它繞過去（第 7–13 輪）

上面最好的 regenC seed 1 沒有方塊，但連鎖走到彎道就停了（原版也停在那裡）。骨牌是 U 形排列，真實的連鎖會繞過彎道把後排推倒。

| 名稱 | 做法 | seed | 連鎖過彎 | 備註 |
|---|---|---|---|---|
| regenF | 遮罩擴到整條後排（6.3%）＋ caption 說要繼續倒 | 1 | ✗ | 後排完全沒動。不是遮罩擋住，是模型自己不讓它過彎；文字控制不了 |
| regenG | 遮罩 F ＋第二個目標力（`--merge_rows`，後排 (620, 275)、175°） | 1 | △ | 後排倒了，但遮罩一打開（第 25 幀）中段就一幀內全倒，比波早 |
| **regenH** | 第二個目標力延後到第 44 幀才出現（`--goal2_start 44`）＋後排遮罩跟著波前打開（`regen.py mask --wave 700 45 10`，3.7%） | 1 | ○ | 連續繞過彎道；彎道第 28–38 幀偏亂 |
| **regenH** | 同上 | **0** | **○** | **一次生成裡最好**：彎道是整齊的扇形；第 30 幀左右有 2–3 幀遲疑；結束時後排最左 3、4 張還站著 |
| regenH | 同上 | 2 | △ | 遮罩一開始（第 24→26 幀）彎道已在倒的骨牌站回去，之後重新倒、後排照常倒；終態乾淨 |
| cont_C1 | 分兩段：第二段從 regenC seed 1 最後一幀起、目標力推彎道旁的後排 | 0 | ○ | 後排倒得自然，但彎道彈出一張骨牌飛到右邊 |
| **regenK2 → `two_stage_C1_K2.mp4`** | 第二段從 regenC seed 1 **第 40 幀**起，後排＋彎道以外鎖成前段的畫面，再接成一支（92 幀） | 0 | **○** | **彎道最乾淨、後排倒到拱門**；第 40→41 幀接點彎道有一幀小跳動，之後 4–6 幀遲疑 |
| regenL | 第二段提早 20 幀起跑（想去掉接點） | 0 | ✗ | 遮罩一打開，彎道已倒的骨牌全部站回去 |
| regenHr | regenH ＋ RePaint 重取樣（`--repaint_resample 1 --repaint_resample_steps 26`，78 分鐘） | 1 | ○ | 彎道比 regenH seed 1 乾淨、後排整排倒到拱門；但起點第 25–28 幀有一張骨牌被畫成正面站著再倒下（重取樣修不了起點） |
| **regenHe** | regenH ＋起點漸進放開（`regen.py mask --ease 0.8 0.93` → `domino_push_maskHe.npy`；起點後前 2 格 latent 先鎖成原片，噪聲降到 0.8／0.93 以下才放開） | 2 | ○ | 同 seed 的 regenH 會站回去，這支不會，接點沒有跳動；第 26–35 幀波慢下來（原版速度的 1/3–1/2），第 36 幀恢復 |
| **regenHe** | 同上 | 1 | ○ | 同 seed 的 regenH／regenHr 在第 25–28 幀會畫出一張正面站著的骨牌，這支沒有，接著原本的姿態倒；彎道第 30–38 幀有一張偏大的骨牌；後排整排倒到拱門 |
| **regenHe** | 同上 | 0 | ○ | 和 regenH seed 0 幾乎一樣（整齊的扇形），接點更乾淨 → 漸進放開對本來就好的 seed 沒有副作用。**這套做法 3 個 seed 都過彎、都沒有站回去** |
| regenHe | 同上 | 3 | ○／△ | 過彎、後排幾乎整排倒完、沒有站回去；但起點第 25–28 幀有一道白色拖影（合成時把原片靜止的地方換回原片後，剩波前旁邊一小段），彎道第 34–42 幀偏亂。**4 個 seed 都過彎** |
| **regenR3** | 同一套做法換底片：`06_resample/seed3/orig.mp4`（自己生成、連鎖一樣停在彎道）。遮罩 `seed3base_maskHe.npy`，參數相同，只多 `--also 672 280 776 400` 放開彎道末端 | 0 | **○** | 第一次就繞過彎道、後排接著倒（影片結束時倒了約七成）；沒有停頓，不用抽幀。結果在 `seed3base/` |
| regenR3 | 同上 | 1 | △ | 過彎、後排接著倒，沒有停頓；但第 50–54 幀彎道頂端糊成一團，之後彎道外側多一張往外凸的平板 |
| regenR3 | 同上 | 2 | ○ | 過彎、後排接著倒，沒有停頓；彎道上倒下的骨牌看得到點數；彎道末端最後收成尖角 |
| regenR3c | regenR3 ＋描述加一句「每張骨牌倒下時和倒下後黑點都保持清楚」（`inputs/domino_push_goal2late_dots.csv`） | 0 | ○ | 和 regenR3 seed 0 差不多（整齊的扇形，連鎖快約 4 幀）；彎道上倒下的骨牌仍然大多沒有點數 |
| regenR3c | 同上 | 1 | △ | 第 50–54 幀那團糊變小，但彎道外側還是凸出幾張大平板 → 改描述幫助很小 |
| regenHe36 | regenHe ＋第二個目標力提早到第 36 幀（`--goal2_start 36`） | 2 | ○ | 後排整排倒到拱門；第 26–32 幀波幾乎停住（比 regenHe 短 3 幀但更慢）→ 目標力的時間不是變慢的主因 |
| **`*_retime.mp4`** | 以上各支用 `regen.py composite --retime 0.5` 重新合成：把重畫開始後波幾乎停住（低於原本波速一半）的幀抽掉；那段時間遮罩外是靜止的 | 0、1、2 | **○** | **彎道的停頓消失**，各抽 5–7 幀，影片剩 58–60 幀（regenHe seed 1 本來就沒停，只抽 1 幀）。最好的兩支：`regenH_seed0_retime.mp4`（彎道最整齊）、`regenHe36_seed2_retime.mp4`（後排倒得最完整） |

- 關鍵是**目標力**：Goal Force 的控制訊號才決定「誰要往哪倒」。放開遮罩、改 caption 都沒用。
- 第二個目標力要**延後出現**，而且後排的遮罩要**跟著波前打開**，不然骨牌會比波早倒。
- 合成時的兩個修正（`regen.py blend()`）：補回 Goal Force 輸出偏暗的色調差（每通道 0.8–2.9 灰階）；`--lazy 16` 讓遮罩內還沒開始動的地方繼續用原像素，避免整塊突然變糊。
- 重現 regenH：`GF_EXTRA='--merge_rows --goal2_start 44 --repaint_video <gallery 81 幀> --repaint_mask domino_push_maskH.npy --repaint_tag regenH' bash scripts/run_goalforce.sh experiments/07_regen/gf_outputs '0' experiments/07_regen/inputs/domino_push_goal2late.csv`
- 重現兩段式：先有 regenC seed 1 → `inputs/cont_C1f40.csv` + `cont_C1f40_lock81.mp4` + `cont_C1_maskK.npy` 跑 `regenK2` → `regen.py join --a regenC_seed1.mp4 --a_end 40 --gen <regenK2> --mask cont_C1_maskK.npy --lazy 16`。

對照：`dominoRepair/review/進度_局部重畫_第11輪{.jpg,.mp4,_全畫面.mp4}`、`review/簡單對照_子題1_單回合修復.jpg`。每一輪的細節在 `dominoRepair/METHODS_LOG.md`。

## 還沒做的
- regenH 換 seed 2、加 RePaint 重取樣（`regenHr`）：已排隊。
- 遮罩 C 系列的穩定性測試（regenCr、regenE、regenD seed 1/3）擱在 `queue_old_maskC.txt`：它們都會卡在彎道，先不跑。
- 換圖片：`../08_new_images/`。
- 自動化：遮罩的框、波前的位置和速度、第二個目標力的位置和時間，現在都是人工看影片決定的。
