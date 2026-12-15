# Prompt（caption）和箭頭的設計說明

> **結論：用 [03_dual_new_prompt](03_dual_new_prompt/) 的 prompt（寫出碰撞路徑，方向交給 A、B 兩支箭頭）。**
>
> 因為 [baseline](01_baseline/) 和 [dual](02_dual/) 用的 goal、order 兩種 prompt，雙目標都是 0 成功（0/32、0/18）。
>
> prompt 的原文：[03_dual_new_prompt/data/](03_dual_new_prompt/data/)（每個場景一個 CSV，`caption` 欄）

Goal Force 的每支影片有兩種條件：
- **箭頭（控制訊號）**：在某顆球上畫一個目標力（goal force），指定它「被撞之後要往哪個方向動」；或在母球上畫一個直接力（direct force），指定「怎麼推母球」。
- **caption（文字 prompt）**：描述影片內容的一段英文。

我們的任務需要**兩個目標**（A 球、B 球各一支箭頭），但原版 Goal Force 一次只吃一個目標力。所以每個實驗的差別，就在於「兩個目標分別用什麼方式告訴模型」。

名詞：**C** = 被球桿推的球（多半是白色母球）；**A** = 第一個目標球；**B** = 第二個目標球。

---

## 一、兩種 caption：goal 和 order（01_baseline、02_dual 使用）

產生程式：`01_baseline/make_inputs.py` 的 `caption()` 和 `order_caption()`。

| | goal caption | order caption |
|---|---|---|
| 寫什麼 | **只寫目標方向**：A 往哪動、B 往哪動 | **只寫碰撞順序**：母球先撞 A，之後 B 被撞 |
| 不寫什麼 | 不寫誰撞誰、不寫順序 | 不寫方向；也不指定 B 是被誰撞的（讓模型自己決定） |
| 方向的寫法 | 角度換成 8 個方位詞（to the right、to the upper left …） | — |
| 想測試的事 | 只給「結果」，模型能不能自己規劃出路徑 | 只給「順序」，模型能不能自己找出方向 |

pool8 的例子：
- goal：*A cue stick strikes the white cue ball once. As a result, the red ball moves to the lower left, and the yellow ball moves to the lower left. The camera is static.*
- order：*A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the yellow ball is hit. The camera is static.*

兩種 caption 都只是「文字上」提到兩個目標；箭頭的給法由各實驗決定（見下）。

---

## 二、三個實驗的差異

| | 01_baseline | 02_dual | 03_dual_new_prompt |
|---|---|---|---|
| 箭頭數 | **1 支**（只放在 A 或只放在 B） | **2 支**（A、B 同時） | **2 支**（A、B 同時） |
| 另一個目標怎麼給 | 只寫在 caption 裡 | 箭頭 | 箭頭 |
| caption | goal 或 order（兩種都跑） | goal 或 order（兩種都跑） | **寫出完整路徑**（新寫法，見下） |
| 每個場景的影片數 | 2 種箭頭 × 2 種 caption = 4 | 2 種 caption = 2 | 1 |
| 總數 | 8 × 4 = 32 | 9 × 2 = 18（多一個 pool4chain） | 8 |
| CSV 列數 | 1 列 | 2 列（A 一列、B 一列） | 2 列 |
| 推論參數 | 原版 | `--merge_rows`（把兩列的箭頭合成一支影片） | `--merge_rows` |
| 箭頭力道 | 100 | 100 | 100 |
| 結果 | 雙目標 0/32 | 0/18 | 待評分 |

### 01_baseline：一支箭頭 + 文字
- `arrowA`：箭頭在 A，B 的目標只寫在 caption 裡。
- `arrowB`：箭頭在 B，A 的目標只寫在 caption 裡。
- 目的：測試原版模型能不能靠「一支箭頭 + 文字」同時完成兩個目標。
- 結果：箭頭在 B 時，8/16 支母球跳過 A，直接撞 B（走捷徑）。

### 02_dual：兩支箭頭（零樣本）
- caption 和 baseline 完全一樣（goal 或 order）。
- 兩支箭頭的控制訊號相加後一起給模型。模型訓練時從沒看過兩個目標力，所以是「零樣本」。
- 箭頭方向和 baseline 相同。
- 結果：13/18 支在像素上最接近「只給 A 箭頭」的影片，B 的箭頭幾乎被忽略。只有 `pool8_dual_order`，第二支箭頭有明顯效果。

### 03_dual_new_prompt：兩支箭頭 + 寫出路徑
- 和 02_dual 一樣同時給兩支箭頭，但 caption 改成**把整條碰撞路徑寫出來**：誰先撞誰、接著誰再撞誰。
- 2026-11-30 使用者依照撞球實際的跑法修改：

| 場景 | 打法 | caption（中間那段） |
|---|---|---|
| pool1 | 開侖：黃(C)→紅(A)，黃再→白(B) | The yellow ball hits the red ball first, and then the yellow ball keeps rolling and hits the white ball. |
| pool2 | 開侖：白→紅(A)，白再→綠(B) | The cue ball hits the red ball … first, and then the cue ball glances off and hits the green ball. |
| pool3 | 開侖 + 顆星：白→黃(A)，白彈到角落附近，再→紅(B) | The cue ball hits the yellow ball first, then bounces off the cushion near the corner, and then hits the red ball. |
| pool4 | 開侖：白→藍(A)，白再→黃(B) | The cue ball hits the blue ball first, and then the cue ball glances off and hits the yellow ball. |
| pool5–8 | 接力：白→A，A 再→B | The cue ball hits the X ball first, and then the X ball rolls on and hits the Y ball. |

- 開侖（carom）：母球撞到 A 之後，**母球自己**再去撞 B。
- 接力（chain）：母球撞 A，**A** 再去撞 B。
- caption 寫出了順序和路徑，但沒有寫方向，方向由兩支箭頭表示。
- 箭頭方向：pool1–4 用 `make_inputs.solve(sc, "carom")` 重新計算；pool5–8 和 02_dual 相同。
- 產生程式：`03_dual_new_prompt/make_dualnew_inputs.py` 的 `PROMPTS`。

---

## 三、05_plan_to_video（B1、B2）的 caption

這是計劃書 v3 的**主要方法**：先用 2D world model 模擬、共同規劃出一次推法，再交給 Goal Force 生成。這組 caption 是規劃器**根據模擬結果自動產生**的（`make_plan_inputs.py` 的 `caption_from_sim()`），同時寫出順序和方向：

*A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static.*（pool8）

| | 箭頭 | caption |
|---|---|---|
| B1 | 1 支**目標力**，放在 A：規劃器算出的精確方向和力道 | 模擬出來的路徑 |
| B2 | 1 支**直接力**，放在母球：規劃器算出的推法 | 和 B1 相同 |

B1、B2 都只用 1 支箭頭（在訓練分布內），不需要 `--merge_rows`。

---

## 四、目前以哪個為主？

- **主要方法是 05_plan_to_video 的 B1、B2**（計劃書 v3：world model 先模擬、再生成）。
- **03_dual_new_prompt 是「讓影片模型自己規劃」這一側最強的比較組**：兩支箭頭 + 最完整的文字。它比 01、02 更新，之後的比較組以它為準。
- 01_baseline、02_dual 保留，用來說明「原版模型做不到」。

建議的比較方式：同一個場景，把 03（模型自己規劃）、B1、B2（規劃器規劃）並排看。
