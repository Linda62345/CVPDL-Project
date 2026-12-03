# 成功影片紀錄（2026-12-04，使用者親自看過、判為成功）

**成功的定義**（使用者訂的）：順序對（母球先碰 A，之後 B 被撞）、兩顆球都有撞到、看起來合理。**不要求方向。**
共 **10 支**成功，另外有 1 支「差一點」。原始清單和驗證器的對照在 `08_verify_loop/human/`（`user_review.csv`、README、縮圖 `strips/`）。

實驗 10（學習式規劃器）的 16 支影片在 12/04 06:10 全部跑完：自動判成功 5 支（pool2 × 2、pool7 × 2、pool8 × 1），其中 pool2 46° 是你確認過的 S10，**另外 4 支還沒給你看過**，列在 `08_verify_loop/human/README.md` 最下面的待確認表。

- 路徑都相對於 `twoGoal/experiments/`。
- 每支影片有兩個版本：`…seed_N.mp4` 是生成的影片；`…seed_N-with-prompt.mp4` 多畫了光點 / 力的箭頭和 caption，比較好看。
- 角度：度，y 向上（0° 右、90° 上、180° 左、270° 下）。
- 「畫面裡發生什麼」是我看縮圖（第 0、15、25、35、50、65、80 幀）寫的。
- 「驗證器」是 `08_verify_loop/verifier.py` 的判斷：順序成功（`seq_ok`），以及 A、B 方向和目標差幾度。

**剪輯影片**：一個場景一支 `compilation/success_progression_<場景>.mp4`（pool8、pool7、pool4、pool2，各 1.2–1.7 分鐘，已加入實驗 10 的新影片），全部接在一起的是 `compilation/success_progression.mp4`（約 5.5 分鐘，`compilation/make_compilation.py` 產生，不進 git）。pool8、pool7、pool4、pool2 四個場景，每個場景依實驗順序（01 → 10）放失敗和成功的嘗試，可以看到怎麼從失敗變成成功；片段清單在 `compilation/clips.json`。

## 我從這 10 支看到的（想法）

**1. 能穩定控制的只有「誰先被撞」，不是路線和方向。**
- 直接力推母球，讓「母球先碰 A」變得可靠（6 支成功是直接力）。
- 模型常常不照我們給的路線演：
  - S7 規劃要碰 2 次邊，模型跳過碰邊直接撞 A；
  - S2 的 caption 寫接力，影片演開侖；
  - 差一點的 pool1，物理上紅球該往左下，影片卻照 caption 往右。
- 方向也對的只有 5/10 支。

**2. 成功集中在「A、B 往同一個方向」的接力場景。**
- pool8（5 支）和 pool7（2 支）的 A、B 目標方向一樣，等於「一直線推過去」，是模型最容易演出來的。
- 需要轉角度的開侖只有 pool2（S9、S10）和 pool4（S5）成功。
- pool3、pool6b 一支都沒有。

**3. 規劃器目前看不出比「直接瞄準 A」好（實驗 10 跑完後仍然如此）。**
- 規劃的推法成功 2 支（S6、S7），直接瞄準也是 2 支（S8、S9）。
- 學習式規劃器 16 支（8 場景 × 2 個推法）：自動判成功 5 支、3 個場景（pool2、pool7、pool8），**和 07 成功過的場景完全一樣**，沒有新增場景。07 直接瞄準是 4/8 個場景、07 規劃 v2 是 3/8。
- 失敗的原因和以前一樣：
  - pool4 的兩個推法在模擬裡都不碰邊、A/B 方向誤差 < 9°，影片裡白球撞到藍球，但**第二段碰撞沒發生**；
  - pool5 白球直接消失、兩顆目標球自己動；pool8 324° 紅球被撞後消失；
  - pool3、pool6b 白球撞 A 之後偏走，B 沒被撞。
- 模擬裡要碰邊的推法，影片裡都**不會碰邊**：pool8 15°（模擬碰 2 次邊）是直接撞紅、紅撞黃才成功的，和 S7（16°）一模一樣。
- 學習式規劃器的 S10 和直接瞄準的 S9 只差 4.4°，畫面幾乎一樣。
- 在「順序對就算成功」的定義下，瞄準 A 本來就是最自然的做法。規劃的價值只可能出現在「方向也要對」的時候，而這部分目前樣本太少。
- 有一個好消息：第 20 步的預覽和最後影片的判斷 **16/16 一致**，預覽判失敗就停的話，這批可以停掉 11 支、不會漏掉任何成功。

**4. caption 的影響可能比推的方向大。**
- S7、差一點的 pool1 都是照 caption 演，不是照推的方向；
- 但 S1、S2 換了 caption，畫面卻幾乎一樣。
- 兩種情況都有，需要一個乾淨的對照實驗：同一個推法，只換 caption。

**5. seed 在某些場景有影響。**
- S5（pool4）只有 seed 2 成功，同條件的 seed 0、1 都是 B 沒動。
- 對「差一點」的場景（pool1、pool4、pool6b），多跑幾個 seed 可能比改推法更有效。

**6. 要注意幻覺。** S8 的紅球被撞後消失，你算成功、驗證器不算。報告裡如果要嚴格，可以把有幻覺的另外標註。

### 對期末報告的建議
- **主結果**：
  - 用直接力推母球，影片模型可以演出「母球 → A → B」兩段碰撞；
  - 但只在部分場景成功（10 支、4 個場景），而且大多是 A、B 同方向的接力；
  - 拿掉直接力（只給目標力）時成功率低很多。
- **失敗的原因**（每一點都有影片當例子）：
  - 第二段碰撞傳不出去（pool4、pool6b 的 B 不動）；
  - 不會碰邊反彈（S7）；
  - 方向不照指定（只有一半方向對）；
  - 幻覺（S8）。
- **誠實的限制**：
  - 規劃器沒有贏過直接瞄準；
  - 大多只有 1 個 seed；
  - 方向的達成率低。
- **還可以補的實驗**（都很小）：
  1. caption 對照：同一個推法，只換 caption，pool1、7、8，約 6 支；
  2. 差一點的場景多跑 seed：pool1 L1、pool4 B2v2，各 2–3 個 seed；
  3. 確認實驗 10 自動判成功的 4 支（見 `08_verify_loop/human/README.md`）。

## 總表

| # | 實驗 / 條件 | 場景 | seed | 給模型的力 | 角度 / 力道 | caption 類型 | A 方向誤差 | B 方向誤差 |
|---|---|---|---|---|---|---|---|---|
| S1 | 02 dual / order | pool8 | 0 | 目標力 × 2（A、B 各一） | A 215.3° / 100；B 215.3° / 100 | 只寫順序 | 118°（A 幾乎沒動） | 0.8° |
| S2 | 03 dual_new_prompt | pool8 | 0 | 目標力 × 2 | A 215.3° / 100；B 215.3° / 100 | 手寫路徑 | —（A 沒動） | 14° |
| S3 | 05 B1 | pool8 | 0 | 目標力 × 1（A） | A 215.8° / 268.4 | 模擬結果 | 20° | 13° |
| S4 | 05 B2 | pool7 | 0 | 直接力（推母球） | 推 129.5° / 70.6 | 模擬結果 | 2° | 7° |
| S5 | 07 B1v2 | pool4 | 2 | 目標力 × 1（A） | A 351.6° / 310.7 | 模擬結果 | 140°（藍球沒往右） | 44° |
| S6 | 07 B2v2 | pool7 | 2 | 直接力（規劃的推法） | 推 129.5° / 391.4 | 模擬結果 | 30° | 6° |
| S7 | 07 B2v2 | pool8 | 0 | 直接力（規劃的推法，規劃要碰 2 次邊） | 推 16° / 400 | 模擬結果 | 12° | 52° |
| S8 | 07 B2naive | pool8 | 0 | 直接力（瞄準 A 的中心） | 推 328.9° / 400 | 模擬結果 | 114° | 60° |
| S9 | 07 B2naive | pool2 | 0 | 直接力（瞄準 A 的中心） | 推 41.6° / 400 | 模擬結果 | 9.5° | 12° |
| S10 | 10 學習式規劃器 L0 | pool2 | 0 | 直接力（學習式規劃器的推法） | 推 46° / 400 | 沿用 07 B2v2 | 9.6° | 4.5° |
| 差一點 | 10 學習式規劃器 L1 | pool1 | 0 | 直接力（學習式規劃器的推法） | 推 220° / 400 | 沿用 07 B2v2 | — | B 沒被撞 |

統計：
- 10 支成功裡，**直接力 6 支、目標力 4 支**。
- 場景：pool8 5 支、pool7 2 支、pool2 2 支、pool4 1 支。
- 方向也對（A、B 都在 45° 內）的只有 5 支：S3、S4、S6、S9、S10。

---

## 每支影片

### S1　02 dual（order caption）pool8 seed 0
- 檔案：`02_dual/outputs/order/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_100.0__tgt_indirect_angle_215.3__goal2_0.40_0.12_100.0_215.3__seed_0.mp4`
- 給模型的：
  - 兩個目標力光點，`--merge_rows` 合成一個控制訊號；
  - A（紅）的光點 215.3°，B（黃）的光點 215.3°，力道都是 100；
  - 沒有直接力。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the yellow ball is hit. The camera is static.*
- 畫面裡發生什麼：
  1. 白球往右下走，約第 24 幀碰到紅球；
  2. 紅球幾乎沒動，白球反彈往左下；
  3. 約第 46 幀白球撞到黃球，黃球往左下出框。
  - 實際上是**開侖**（白 → 紅，白 → 黃），不是設計的接力。
- 驗證器：順序成功 ✓；A 誤差 118°（紅球幾乎沒動），B 誤差 0.8°。
- 備註：
  - 這是「第二個光點確實有作用」的例子。01 的 arrowA 只撞紅、arrowB 直接撞黃，這支把兩者組合起來了。
  - 11/30 你也說過這支「最成功」。

### S2　03 dual_new_prompt pool8 seed 0
- 檔案：`03_dual_new_prompt/outputs/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_100.0__tgt_indirect_angle_215.3__goal2_0.40_0.12_100.0_215.3__seed_0.mp4`
- 給模型的：和 S1 一樣，兩個目標力光點，都是 215.3° / 100。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the red ball rolls on and hits the yellow ball. The camera is static.*
- 畫面裡發生什麼：和 S1 幾乎一樣。白碰紅，紅不動；白偏到左下撞黃，黃往左下。
- 驗證器：順序成功 ✓；A 沒有動，所以沒有方向；B 誤差 14°。
- 備註：
  - caption 寫的是接力（紅去撞黃），影片卻是開侖（白去撞黃），**caption 的路徑沒有被照著演**。
  - 和 S1 只差在 caption，畫面卻幾乎相同，所以在這個場景裡 caption 的影響很小。

### S3　05 B1 pool8 seed 0
- 檔案：`05_plan_to_video/outputs/B1/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_268.4__tgt_indirect_angle_215.8__seed_0.mp4`
- 給模型的：一個目標力光點在 A（紅），角度 215.8°，力道 268.4。角度是 05 的規劃器模擬出 A 被撞後的方向。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static.*
- 畫面裡發生什麼：**標準的接力**。白球碰紅球，紅往左下，約第 47 幀撞到黃球，黃往左下出框；白球只移動一點點。
- 驗證器：順序成功 ✓；A 誤差 20°、B 誤差 13°，方向也對。
- 備註：目標力成功的例子中，最接近設計的一支。

### S4　05 B2 pool7 seed 0
- 檔案：`05_plan_to_video/outputs/B2/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_70.6__prj_angle_129.5__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 129.5°（左上），力道 70.6。這是 05 規劃器的推法，不碰邊。
- caption：*A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static.*
- 畫面裡發生什麼：**標準的接力**。白球往左上撞黃球，黃往左撞到紅球，紅往左。
- 驗證器：順序成功 ✓；A 誤差 2°、B 誤差 7°，**方向最準的一支**。
- 備註：pool7 的球靠近畫面上緣，球很小。

### S5　07 B1v2 pool4 seed 2
- 檔案：`07_plan_v2/outputs/B1v2/step-3000_pool4__prj_coords_0.40_0.31__tgt_coords_0.75_0.55__prj_mass_-1.0__tgt_mass_-1.0__prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_310.7__tgt_indirect_angle_351.6__seed_2.mp4`
- 給模型的：一個目標力光點在 A（藍），角度 351.6°（往右），力道 310.7。角度是 07 規劃器 v2 模擬出的 A 方向。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static.*
- 畫面裡發生什麼：
  1. 白球往右上碰到藍球（約第 23 幀）；
  2. 白球繼續往上撞黃球（約第 38 幀），黃球往畫面上方走。
  - 這是設計的**開侖**。藍球沒有明顯往右走。
- 驗證器：順序成功 ✓；A 誤差 140°（藍球幾乎沒照光點走），B 誤差 44°。
- 備註：
  - **pool4 唯一的成功**。B2v2 的 pool4 三個 seed 都是 B 沒動。
  - 同條件的 seed 0、1 失敗，所以在這個場景 seed 有影響。

### S6　07 B2v2 pool7 seed 2
- 檔案：`07_plan_v2/outputs/B2v2/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_391.4__prj_angle_129.5__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_2.mp4`
- 同一支影片的另一份：`08_verify_loop/outputs/preview_B2v2/` 裡同名的檔案。08 用相同輸入重新生成，逐像素相同。你列的 #6 和 #9 就是這一支。
- 給模型的：直接力推白球，角度 129.5°，力道 391.4。這是 07 規劃器 v2 的推法，和 S4 同一個角度，只是力道不同。
- caption：和 S4 相同。
- 畫面裡發生什麼：白球往左上撞黃球，黃球和紅球都往左；黃球之後往左下走，經過黑球旁邊。
- 驗證器：順序成功 ✓；A 誤差 30°、B 誤差 6°。
- 你的評語：「不完全對，但是滿有趣的」→ 先算成功。
- 備註：同條件的 seed 0、1，驗證器也判成功，但你還沒看過。

### S7　07 B2v2 pool8 seed 0
- 檔案：`07_plan_v2/outputs/pool8/B2v2/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_16.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 16°（右上），力道 400。這是 07 規劃器 v2 允許碰邊後的推法，規劃要碰 2 次邊。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static.*
- 畫面裡發生什麼：
  1. 白球**沒有往右上去碰邊**，而是直接碰紅球（約第 19 幀）；
  2. 紅球往左下，約第 45 幀撞到黃球；
  3. 黃球往左、紅球從畫面下方出去。
  - 是**接力**，但沒有照規劃碰邊。
- 驗證器：順序成功 ✓；A 誤差 12°，B 誤差 52°（黃球偏左）。
- 備註：模型沒照推的方向（16°）走，而是照 caption 演了接力，這是「caption 比推的方向更有影響」的例子之一。

### S8　07 B2naive pool8 seed 0
- 檔案：`07_plan_v2/outputs/pool8/B2naive/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_328.9__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 328.9°，也就是瞄準紅球中心（對照組），力道 400。
- caption：和 S7 相同。
- 畫面裡發生什麼：
  1. 白球撞紅球（約第 15 幀）後，**紅球消失**（生成的瑕疵）；
  2. 白球往右走出畫面；
  3. 黃球在後半段往左上移動。
- 驗證器：順序成功 ✗。黃球開始動時旁邊沒有球，判成「B 不是被撞的」。A 誤差 114°、B 誤差 60°。
- 你的判斷：成功（你列了整個 pool8 資料夾，確認兩支都算）。
- 備註：**這是你和驗證器唯一不一致的一支**。如果報告要嚴格，可以註明「有幻覺（紅球消失）」。

### S9　07 B2naive pool2 seed 0
- 檔案：`07_plan_v2/outputs/pool2/B2naive/step-3000_pool2__prj_coords_0.55_0.21__tgt_coords_0.75_0.50__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_41.6__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 41.6°，瞄準 A（白球右上方的紅球）的中心，力道 400。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static.*
- 畫面裡發生什麼：
  1. 白球往右上撞紅球（約第 19 幀），紅球往右上；
  2. 白球偏出去往上走，約第 50 幀撞到綠球，綠球移動。
  - 是設計的**開侖**。
- 驗證器：順序成功 ✓；A 誤差 9.5°、B 誤差 12°，方向也對。
- 備註：
  - 07 的規劃器認為這個場景**不碰邊做不到**，只能碰 1 次邊（推 290.5°），而那支規劃的影片失敗了。
  - 直接瞄準 A 反而成功。這是「模擬器和影片模型的物理不一致」最好的例子。

### S10　10 學習式規劃器 L0 pool2 seed 0
- 檔案：`10_learned_planner/videos/outputs/pool2/L/step-3000_pool2__prj_coords_0.55_0.21__tgt_coords_0.75_0.50__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_46.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
  - 你看的是第 20 步的預覽（同名 `-preview_step20.mp4`）。
- 給模型的：直接力推白球，角度 46°，力道 400。這是學習式規劃器（規劃網路 + world model 提出、模擬器驗證）選的推法，模擬裡要碰 1 次邊。
- caption：和 S9 相同（沿用 07）。
- 畫面裡發生什麼：和 S9 很像。白球往右上撞紅球（約第 20 幀），再往上撞綠球（約第 50 幀）。
- 驗證器（最後的影片）：順序成功 ✓；A 誤差 9.6°、B 誤差 4.5°，方向也對。
- 你的評語：「有點糊掉，但是算成功」（看的是預覽）。
- 備註：
  - **學習式規劃器的第一支成功**。
  - 推的方向 46° 和 S9 的 41.6° 只差 4.4°，所以兩支很像；模擬裡雖然要碰邊，影片裡並沒有碰邊。

### 差一點　10 學習式規劃器 L1 pool1 seed 0
- 檔案：`10_learned_planner/videos/outputs/pool1/L/step-3000_pool1__prj_coords_0.51_0.67__tgt_coords_0.35_0.42__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_220.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推黃球（pool1 的母球），角度 220°（大致瞄準紅球中心），力道 400。pool1 沒有任何推法能達成目標，這是最佳努力。
- caption：*A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the right and hits the white ball, which moves to the right. The camera is static.*
- 畫面裡發生什麼：黃球往左下碰紅球（約第 18 幀），**紅球往右走向白球**，但在中間停下來，沒碰到白球。
- 驗證器：順序成功 ✗（B 沒動）。
- 你的評語：「感覺再推大力一點就成功，路線很好」。
- 備註：
  - 照物理，朝紅球中心推，紅球應該往左下走；影片卻照 caption 讓紅球往右。所以 caption 可能比推的方向影響更大。
  - 06 發現力道對距離幾乎沒有影響，「推大力一點」不一定有用；可以試的是換 seed，或在 caption 裡強調「rolls all the way to」。
