# 成功影片紀錄（2026-12-04，使用者親自看過、判為成功）

> 本檔只收 01–11 的成功影片（到 12/07）。15、16、17 的使用者判斷各自記在 `15_physics_gf_step30/results/user_labels.json`、`16_stagewise_gf/results/user_labels.json`、`17_learned_alt_plan/results/user_labels.json`。

**成功的定義**（使用者訂的）：順序對（母球先碰 A，之後 B 被撞）、兩顆球都有撞到、看起來合理。**不要求方向。**
共 **19 支**成功（5 個場景），另外有 1 支「差一點」。
- S1–S10 是第一輪看的（12/04 凌晨）。
- S11–S13 是實驗 10 跑完後第二輪看的（12/04 早上）。
- S14、S15 是實驗 11 的配對影片，第四輪看的（12/05）。
- S16–S20 是第六輪看的（12/07）：原本驗證器自動判成功、你還沒看過的影片。
- **S8 已撤回**：第三輪（12/04）你重看 `07_plan_v2/outputs/pool8/B2naive`，判為沒有成功。編號不重排，避免和之前的對話對不上。

原始清單和驗證器的對照在 `08_verify_loop/human/`（`user_review.csv`、README、縮圖 `strips/`）。

- 路徑都相對於 `twoGoal/experiments/`。
- 每支影片有兩個版本：`…seed_N.mp4` 是生成的影片；`…seed_N-with-prompt.mp4` 多畫了光點 / 力的箭頭和 caption，比較好看。
- 角度：度，y 向上（0° 右、90° 上、180° 左、270° 下）。
- 「畫面裡發生什麼」是我看縮圖寫的。
- 「驗證器」是 `08_verify_loop/verifier.py` 的判斷：順序成功（`seq_ok`），以及 A、B 方向和目標差幾度。

**剪輯影片**：
- **只有成功影片的合輯**（12/07 更新）：`compilation/success_reel.mp4`，約 2.2 分鐘。
  - S1–S20 共 19 支（不含撤回的 S8），照 S 編號排；每段上方標 S 編號、場景、實驗、給模型的力、方向誤差。
  - 一個場景一支：`compilation/success_reel_<場景>.mp4`（pool8 6 支、pool7 5 支、pool2 4 支、pool5 3 支、pool4 1 支）。
  - 由 `compilation/make_success_reel.py` 產生（只用 CPU），影片清單從這份文件的「檔案」欄讀，清單存在 `compilation/success_reel.json`。
- **從失敗到成功的過程**（12/07 更新，加了 pool5 和第六輪的判斷）：
  - 一個場景一支：`compilation/success_progression_<場景>.mp4`，有 pool8（1.2 分鐘）、pool7（2.0）、pool4（1.2）、pool2（1.6）、pool5（1.7）。
  - 全部接在一起：`compilation/success_progression.mp4`，約 7.8 分鐘。
  - 每個場景依實驗順序（01 → 11）放失敗和成功的嘗試，可以看到怎麼從失敗變成成功。
  - 由 `compilation/make_compilation.py` 產生（影片不進 git），片段清單在 `compilation/clips.json`。

## 你的評語（12/07 第六輪，自動判成功的影片）

| 你說的 | 對應的影片 | 記錄 |
|---|---|---|
| 成功 | 05 B2 pool8（推 16°）→ **S16** | 驗證器也判成功 |
| 成功；s2「雖然有點糊掉」 | 09 B2orig pool5 seed 1、2（推 110°）→ **S17、S18** | 預覽和最後影片都看了；驗證器也判成功 |
| 算有成功 | 09 B2alt pool5 seed 0（推 96°，第 20 步預覽）→ **S19** | 驗證器也判成功 |
| 算有 | 11 main pool7（推 138°，第 20 步預覽）→ **S20** | 驗證器也判成功 |
| 失敗 | 02 dual_order pool5、09 B2alt pool5 seed 1 | 驗證器判成功 |
| 不算 | 07 B2v2 pool7 seed 0、1 | 驗證器判成功；07 B2v2 pool7 只剩 seed 2（S6） |
| 失敗 | 01 pool5，推 31° 那支（= arrowA_order） | 驗證器也判失敗。自動判成功的是 **arrowB_order（光點 28.3°）**，那支還沒看 |

- **pool5 第一次有確認過的成功**（S17–S19，都來自 09），成功場景從 4 個變成 5 個。
- 驗證器在你看過的 29 支裡 21 支一致；不一致的 8 支裡有 7 支是它多判成功。

## 你的評語（12/05 第四輪，實驗 11）

| 你說的 | 對應的影片 | 記錄 |
|---|---|---|
| 「這幾隻也都跑的不錯」 | 11 pair pool2（推 47°）→ **S14** | 成功。驗證器也判成功。 |
| 同上 | 11 pair pool7（推 138°）→ **S15** | 成功。驗證器判失敗（沒抓到 B 被撞），以你的判斷為準。 |

這兩支是「只換 B 的箭頭」的配對影片：順序保住了，但 B 沒有照新的箭頭方向走（見想法第 9 點）。

## 你的評語（12/04 第三輪，重看 07 的資料夾之後）

| 你說的 | 對應的影片 | 記錄 |
|---|---|---|
| 「`07_plan_v2/outputs/pool1/B2v2` 我剛剛去看，沒有成功」 | 07 B2v2 pool1 seed 0（推 189.5°） | 改成**失敗**。驗證器原本自動判成功：黃撞紅，紅往右約第 56 幀**輕碰**到白球（白球只動 42 px），之後紅球消失、球桿變成一團白影。驗證器把輕碰算成「B 被撞」，看起來並不合理。 |
| 「`07_plan_v2/outputs/pool8/B2naive` 沒有成功啊」 | 07 B2naive pool8 seed 0（= S8） | 改成**失敗**，S8 撤回。第一輪你列了整個 pool8 資料夾、說兩支都算；這次重看後改判。 |
| 「08 不怎麼成功」 | 08 驗收迴圈的 6 支（= 07 第一批 B2v2 pool4、pool7 的重新生成） | 記在 GUIDE 的 08。08 本來就沒有新的推法，是驗證器和提早停止的實驗。pool4 三個 seed 都失敗，pool7 只有 seed 2 你算成功（S6）。 |
| 「10 看起來好像是目前最好的」 | 10 學習式規劃器 | 記在 GUIDE 的 10 和下面的想法第 4 點。用你的判斷，10 是成功支數最多（5 支，4 支你確認過）、場景數並列最多（3 個）的一組。 |

另外，`07_plan_v2/outputs/pool4/`、`pool7/` 底下第一批的影片（B2v2、B1v2、B1delay）原本是**捷徑（symlink）**，所以你打不開。12/04 已經換成真的檔案（從 `07_plan_v2/outputs/B2v2/`、`B1v2/`、`B1delay/` 複製，逐位元組相同），現在可以直接開。

## 我從這些成功影片看到的（想法）

第 1–9 點寫於 S1–S15 時；12/07 加入 S16–S20 後，數字已更新，結論不變。

**1. 推的角度差幾度，影片幾乎不變。S11–S13 其實是 07 影片的「重播」。**

用逐幀平均像素差（0–255）比較兩支影片：

| 比較 | 推的角度差 | 平均像素差 |
|---|---|---|
| S13（pool2 44°）vs S9（07 直接瞄準 41.6°） | 2.4° | **1.3** |
| S11（pool7 131°）vs 07 B2v2 pool7 seed 0（129.5°） | 1.5° | **1.5** |
| 10 pool7 128° vs 131° | 3° | 1.6 |
| S12（pool8 15°）vs S7（07 B2v2 16°） | 1° | 1.8 |
| S13（44°）vs S10（46°） | 2° | 1.8 |
| 10 pool3 16° vs 26°；pool6b 121° vs 132° | 10–11° | 2.8；1.6 |
| **同一個輸入、只換 seed**（07 B2v2 pool7 seed 0 vs 2） | 0° | **3.8** |
| pool8 15°（S12）vs 324°（失敗） | 51° | **10.4** |

- 角度差約 10° 以內時，影片的差異比換 seed 還小。
- 所以實驗 10 的 3 支新成功，和 07 已經成功過的影片幾乎是同一支（同 seed、同 caption、角度只差 1–2°）。**不能當成學習式規劃器的獨立證據。**
- 學習式規劃器在模擬裡把角度調到 1° 的精度，但影片模型對「推的角度」的解析度很粗，這種精度用不到。
- 想要不一樣的結果，要換 seed、換 caption，或換一個差很多（幾十度）的推法；微調角度沒有用。

**2. 能穩定控制的只有「誰先被撞」，不是路線和方向。**
- 直接力推母球讓「母球先碰 A」變得可靠：19 支裡 15 支是直接力。
- 模型常常不照我們給的路線演：
  - S7、S12 規劃要碰 2 次邊，模型跳過碰邊，直接撞 A；
  - S2 的 caption 寫接力，影片演開侖；
  - 差一點的 pool1，物理上紅球該往左下，影片卻照 caption 往右。
- 方向也對（A、B 都在 45° 內）的只有 7/19 支。

**3. 成功集中在少數幾個「好演」的場景。**
- pool8（6 支）和 pool7（5 支）的 A、B 目標方向一樣，等於「一直線推過去」。
- 需要轉角度的開侖：
  - pool2 的 4 支（S9、S10、S13、S14）都是瞄準紅球附近（42–47°），其實是同一種打法；
  - pool4 只有 S5（seed 2）。
- pool5（3 支，S17–S19）也是接力，但只有 09 成功：B2orig 推 110°（07 第一批的最佳努力推法）兩個 seed 都成功；B2alt 推 96°（替代目標）seed 0 成功。01、02、07 的 pool5 你看過都失敗。
- pool3、pool6b、pool1 在你看過的影片裡一支都沒有。

**4. 10 是目前最好的一組（你的看法），但它的成功大多是 07 的重播。**
- 你確認過的成功（12/07 更新）：

| 條件 | 你確認成功 | 成功場景 | 自動判成功、你還沒看 |
|---|---|---|---|
| 05 規劃（B1 + B2） | 3/16 | pool7、pool8（2 個） | — |
| 07 規劃 v2（B2v2） | 2/12 | pool7、pool8（2 個） | — |
| 07 直接瞄準（B2naive） | 1/8 | pool2（1 個） | — |
| 09 替代目標 | 3/9 | pool5（1 個） | — |
| 10 學習式 | 4/16 | pool2、pool7、pool8（3 個） | pool7 128° |
| 11 GF-WM（main + pair） | 3/12 | pool2、pool7（2 個） | — |

- 10 的確是成功最多、而且你確認最多的一組。
- 但第 1 點的像素比較顯示：10 的 pool2 ≈ 07 直接瞄準的 S9、10 的 pool8 ≈ 07 規劃的 S7、10 的 pool7 ≈ 07 規劃 pool7 seed 0。10 等於把 07 兩個條件裡成功的角度湊在一起，**還沒有讓 07 做不到的場景成功**。
- 報告可以寫「10 是目前最好的」，同時註明它的優勢來自「挑到 07 已經會成功的角度」，而不是新的打法。
- pool4 的兩個學習式推法在模擬裡不碰邊、方向誤差 < 9°，影片照樣失敗。瓶頸在影片模型（第二段碰撞傳不出去、不會碰邊），不在規劃。
- 11 的 GF-WM 沒有超過 10：main 1/8。原因主要是推的角度：6 個場景的 caption 和 10 一字不差，pool4 的輸入完全相同、影片逐像素相同；pool8 GF-WM 選了另一側（317°），紅球消失。
- 在「順序對就算成功」的定義下，瞄準 A 本來就是最自然的做法。規劃的價值只可能出現在「方向也要對」的時候，而這部分目前樣本太少。

**5. 幻覺也能「完成」順序。**
- S11（pool7）：白球撞黃球之後**變成一顆橘球**，滾去碰紅球，紅球才動。caption 要的「撞到紅球」是靠幻覺補出來的。
- 07 B2naive pool8（原 S8）：紅球被撞後消失；07 B2v2 pool1：紅球消失、球桿變成白影。這 2 支你重看後都判失敗。
- 看起來你的標準是：**球消失就不算**；球變色但碰撞還在（S11），算成功。報告可以把 S11 標成「順序對但有幻覺」。

**6. caption 寫的方向是「B 會被撞」的關鍵（實驗 11 的對照已驗證）。**
- 12/04 晚上做了乾淨的對照：S10、S11、S12 的推法、力道、seed 都不動，只把 caption 換成不寫方向的「…hits the A ball, and then the B ball is hit.」。
- 結果 **3/3 → 0/3**：三支的母球都有碰到 A，但 B 一次都沒被撞到（自動判斷＋看影格，待你確認；影格 `11_wm_plan/results/caption_ablation_strip.jpg`）。
- pool8 最明顯：caption 寫「紅球往左下」時 A 往 228° 走去撞 B；不寫方向時 A 照推的方向（12°）走，離 B 越來越遠。
- 從 53 支直接力影片量到的也一樣：A 的方向和 caption 寫的方向在 45° 內 74%，B 是 68%。
- 所以**這 14 支的成功，有一部分是 caption 的功勞**：推法負責讓母球碰到 A，caption 負責讓 A、B 往對的方向走。
- 例外是 S1、S2（pool8）：caption 都沒寫方向（order、路徑寫法），但它們用兩個目標力光點，A、B 要往哪走由光點給。直接力推母球時只有一個力，方向資訊只剩 caption 這條路。

**7. seed 比角度更值得花 GPU。**
- 換 seed 造成的差異（3.8）大於角度微調（1.3–2.8），見第 1 點。
- S5（pool4）只有 seed 2 成功，同條件的 seed 0、1 都是 B 沒動。
- 「差一點」的場景（pool1、pool4、pool6b）多跑幾個 seed，比再精修推法更有效。

**8. 第 20 步預覽可以用來提早停。**
- 實驗 10 的 16 支，預覽和最後影片的順序判斷 **16/16 一致**。
- 預覽判失敗就停的話，可以停掉 11 支，不會漏掉任何成功。

**9. 換 B 的箭頭：順序保得住，B 的方向改不動（實驗 11 配對）。**
- 這是原始計劃書的核心問題：第二支箭頭改了，結果會不會跟著改？
- GF-WM 的答案是：推法幾乎不變（0–4°），只改 caption 裡 B 的方向詞。
- 影片：pool2、pool7 換了 B 的箭頭之後**還是成功**（S14、S15），但 B 往原本的方向走，沒有照新的箭頭：
  - S14 B 的新目標 45°（往右上），實際約 108°（往左上，原本的目標方向）；
  - S15 B 的新目標 90°（往上），實際約 178°（往左，和 main 一樣）。
- 4 支配對裡 B 照新方向走的是 0 支。
- 解讀：caption 決定「B 會不會被撞」（第 6 點），但 B 被撞後往哪走主要由撞擊的幾何決定。在直接力推母球、只有一個力的設定下，第二支箭頭的方向目前控制不了。

### 對期末報告的建議
- **主結果**：
  - 用直接力推母球，影片模型可以演出「母球 → A → B」兩段碰撞；
  - 但只在部分場景成功（19 支、5 個場景），而且大多是 A、B 同方向的接力；
  - 拿掉直接力（只給目標力）時成功率低很多。
- **失敗的原因**（每一點都有影片當例子）：
  - 第二段碰撞傳不出去（pool4、pool6b 的 B 不動）；
  - 不會碰邊反彈（S7、S12）；
  - 方向不照指定（不到一半方向對）；
  - 幻覺（07 B2naive pool8、07 B2v2 pool1 的球消失；S11 的變色）。
- **誠實的限制**：
  - 07 的規劃和直接瞄準在 seed 0 打平（各 1/8）；10 學習式最好，但大多是 07 角度的重播；
  - 影片模型對推的角度不敏感，10° 以內的差別幾乎看不出來（第 1 點），所以「成功支數」裡有很多其實是同一支的重播，**用場景數比用支數誠實**；
  - 大多只有 1 個 seed；
  - 方向的達成率低。
- **還可以補的實驗**（都很小）：
  1. ~~caption 對照~~：12/04 晚上已做（實驗 11，第 6 點），caption 不寫方向時 0/3；
  2. 差一點的場景多跑 seed：pool1 L1、pool4 B2v2，各 2–3 個 seed；
  3. 剩下 2 支自動判成功、你還沒看的影片：01 arrowB_order pool5（光點 28.3°）、10 pool7 128°（和 S11 幾乎一樣）。見 `08_verify_loop/human/README.md`。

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
| ~~S8~~ 撤回 | 07 B2naive | pool8 | 0 | 直接力（瞄準 A 的中心） | 推 328.9° / 400 | 模擬結果 | 114° | 60° |
| S9 | 07 B2naive | pool2 | 0 | 直接力（瞄準 A 的中心） | 推 41.6° / 400 | 模擬結果 | 9.5° | 12° |
| S10 | 10 學習式規劃器 L0 | pool2 | 0 | 直接力（學習式規劃器的推法） | 推 46° / 400 | 沿用 07 B2v2 | 9.6° | 4.5° |
| S11 | 10 學習式規劃器 L0 | pool7 | 0 | 直接力（學習式規劃器的推法） | 推 131° / 391.4 | 沿用 07 B2v2 | 2.5° | 117°（追蹤到的是幻覺球） |
| S12 | 10 學習式規劃器 L0 | pool8 | 0 | 直接力（學習式規劃器的推法，規劃要碰 2 次邊） | 推 15° / 400 | 沿用 07 B2v2 | 12.5° | 51° |
| S13 | 10 學習式規劃器 L1 | pool2 | 0 | 直接力（學習式規劃器的推法） | 推 44° / 400 | 沿用 07 B2v2 | 11.1° | 12° |
| S14 | 11 GF-WM 配對（B 換成往右上） | pool2 | 0 | 直接力（GF-WM 的推法） | 推 47° / 400 | 寫目標方向（B 換成 45°） | 11.3° | 62°（對新目標；對原目標 11°） |
| S15 | 11 GF-WM 配對（B 換成往上） | pool7 | 0 | 直接力（GF-WM 的推法） | 推 138° / 391.4 | 寫目標方向（B 換成 90°） | 95° | 88°（對新目標） |
| S16 | 05 B2 | pool8 | 0 | 直接力（05 規劃的推法） | 推 16° / 278.6 | 模擬結果 | 12.7° | 52° |
| S17 | 09 B2orig | pool5 | 1 | 直接力（07 第一批的最佳努力推法） | 推 110° / 400 | 模擬結果 | 1.4° | 22.7° |
| S18 | 09 B2orig | pool5 | 2 | 直接力（同 S17） | 推 110° / 400 | 模擬結果 | 151°（A 方向反了） | 18.1° |
| S19 | 09 B2alt | pool5 | 0 | 直接力（替代目標的推法） | 推 96° / 400 | 替代目標的模擬結果 | 117°（對你的原目標） | 39°（對你的原目標） |
| S20 | 11 GF-WM main | pool7 | 0 | 直接力（GF-WM 的推法） | 推 138° / 391.4 | 寫目標方向 | 172° | 18.9° |
| 差一點 | 10 學習式規劃器 L1 | pool1 | 0 | 直接力（學習式規劃器的推法） | 推 220° / 400 | 沿用 07 B2v2 | — | B 沒被撞 |

統計：
- 19 支成功裡（不含撤回的 S8），**直接力 15 支、目標力 4 支**。
- 場景：pool8 6 支、pool7 5 支、pool2 4 支、pool5 3 支、pool4 1 支。
- 方向也對（A、B 都在 45° 內）的有 7 支：S3、S4、S6、S9、S10、S13、S17。
- 依實驗：02 1 支、03 1 支、05 3 支、07 4 支、09 3 支、10 4 支、11 3 支。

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

### S8（已撤回）　07 B2naive pool8 seed 0
- 檔案：`07_plan_v2/outputs/pool8/B2naive/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_328.9__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 328.9°，也就是瞄準紅球中心（對照組），力道 400。
- caption：和 S7 相同。
- 畫面裡發生什麼：
  1. 白球撞紅球（約第 15 幀）後，**紅球消失**（生成的瑕疵）；
  2. 白球往右走出畫面；
  3. 黃球在後半段往左上移動。
- 驗證器：順序成功 ✗。黃球開始動時旁邊沒有球，判成「B 不是被撞的」。A 誤差 114°、B 誤差 60°。
- 你的判斷：第一輪算成功（你列了整個 pool8 資料夾，確認兩支都算）；**第三輪重看後改判沒有成功**。
- 備註：現在你和驗證器在這支上是一致的（都判失敗）。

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
- 給模型的：直接力推白球，角度 46°，力道 400。這是學習式規劃器（inverse model + forward model 提出、模擬器驗證）選的推法，模擬裡要碰 1 次邊。
- caption：和 S9 相同（沿用 07）。
- 畫面裡發生什麼：和 S9 很像。白球往右上撞紅球（約第 20 幀），再往上撞綠球（約第 50 幀）。
- 驗證器（最後的影片）：順序成功 ✓；A 誤差 9.6°、B 誤差 4.5°，方向也對。
- 你的評語：「有點糊掉，但是算成功」（看的是預覽）。
- 備註：
  - **學習式規劃器的第一支成功**。
  - 推的方向 46° 和 S9 的 41.6° 只差 4.4°，所以兩支很像；模擬裡雖然要碰邊，影片裡並沒有碰邊。

### S11　10 學習式規劃器 L0 pool7 seed 0
- 檔案：`10_learned_planner/videos/outputs/pool7/L/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_391.4__prj_angle_131.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 131°（往左上），力道 391.4。模擬裡不碰邊，A 誤差 8°、B 誤差 19.5°。
- caption（沿用 07 B2v2）：*A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static.*
- 畫面裡發生什麼：
  1. 白球往左上，約第 12 幀撞到黃球（A），黃球往上邊走。
  2. 白球在第 14 幀左右**變成一顆橘球**，繼續往左上滾，約第 22 幀碰到紅球（B），紅球動了一下。
  - 順序對、兩顆球都有被撞，但「撞紅球」的是變色後的母球，不是 caption 寫的黃球。
- 驗證器：順序成功 ✓；A 誤差 2.5°、B 誤差 117°（追蹤到的 B 方向受幻覺干擾）。
- 備註：
  - 和 07 B2v2 pool7 seed 0（129.5°）幾乎是同一支影片（像素差 1.5）；和 10 的 128°（沒列）也幾乎一樣（1.6）。
  - S6 是同一個設定換 seed 2，畫面不一樣（沒有變色，是黃球帶著紅球一起往左），所以 pool7 的 seed 會改變演法，角度不會。

### S12　10 學習式規劃器 L0 pool8 seed 0
- 檔案：`10_learned_planner/videos/outputs/pool8/L/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_15.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`（第 20 步預覽也列了：同名 `-preview_step20.mp4`）
- 給模型的：直接力推白球，角度 15°，力道 400。模擬裡要**碰 2 次邊**才撞紅，A 誤差 4.5°、B 誤差 14.3°。
- caption（沿用 07 B2v2）：*A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static.*
- 畫面裡發生什麼：白球直接往右下碰紅球（約第 16 幀，**沒有碰邊**），紅球往左下滾，約第 48 幀撞到黃球，黃球往左移動。標準的接力。
- 驗證器：順序成功 ✓；A 誤差 12.5°、B 誤差 51°。
- 備註：和 S7（07 B2v2 16°）幾乎是同一支（像素差 1.8）。模型照 caption 演「白撞紅、紅撞黃」，完全不理規劃的碰邊路線。

### S13　10 學習式規劃器 L1 pool2 seed 0
- 檔案：`10_learned_planner/videos/outputs/pool2/L/step-3000_pool2__prj_coords_0.55_0.21__tgt_coords_0.75_0.50__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_44.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 44°，力道 400。模擬裡要碰 2 次邊，A 誤差 2.7°、B 誤差 54°。
- caption：和 S9、S10 相同（沿用 07）：*… The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. …*
- 畫面裡發生什麼：白球往右上，約第 20 幀碰紅球（A），紅球往右；白球偏出去往上，約第 50 幀碰到綠球（B），綠球移動。開侖，沒有碰邊。
- 驗證器：順序成功 ✓；A 誤差 11.1°、B 誤差 12°，方向也對。
- 備註：和 S10（46°）像素差 1.8、和 S9（41.6°）只有 1.3。pool2 的 3 支成功其實是同一支影片的三個版本。

### S14　11 GF-WM 配對 pool2 seed 0（B 的箭頭換成往右上）
- 檔案：`11_wm_plan/outputs/pair/step-3000_pool2__prj_coords_0.55_0.21__tgt_coords_0.75_0.50__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_47.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 47°，力道 400。GF-WM 替「A 不變、B 改成 45°」挑的推法，和原本箭頭的推法（main）一樣是 47°。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper right. The camera is static.*（和 S9、S10、S13 只差最後 B 的方向詞：upper left → upper right）
- 畫面裡發生什麼：白球往右上碰紅球（A），紅往右上；白球偏出去往上碰到綠球（B），綠球往左上移動。開侖。
- 驗證器：順序成功 ✓；A 誤差 11.3°；B 約 108°，和新目標（45°）差 62°，和原本的目標（119°）只差 11°。
- 備註：
  - 和 S10 像素差 1.8、和 S13 只有 1.4，又是同一支影片的另一個版本。
  - main（同樣 47°，caption 寫 B 往左上）驗證器判失敗。兩支只差 caption 的一個方向詞，像素差 2.1，結果一成一敗。

### S15　11 GF-WM 配對 pool7 seed 0（B 的箭頭換成往上）
- 檔案：`11_wm_plan/outputs/pair/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_391.4__prj_angle_138.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 138°，力道 391.4。和 main 相同的推法。
- caption：*A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left. Then the cue ball glances off and hits the red ball, which moves toward the top of the frame. The camera is static.*（B 換成往上之後，GF-WM 判斷要用開侖）
- 畫面裡發生什麼：白球往左上碰到黃球（A），黃球往右上走一點；白球繼續往左撞到紅球（B），紅球往左滾，白球之後從上緣出去。
  - 打法照 caption 演了開侖，但 A、B 的方向都沒照 caption（caption 寫 A 往左、B 往上）。
- 驗證器：順序 ✗（沒抓到 B 被撞），**你判成功**。A 誤差 95°；B 約 178°，和新目標（90°）差 88°。
- 備註：和 S11 像素差 2.8、和 main 2.7，比 pool2 那組更不像重播。main（caption 寫接力）也演成開侖，兩支的 B 都往左。

### S16　05 B2 pool8 seed 0
- 檔案：`05_plan_to_video/outputs/B2/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_278.6__prj_angle_16.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`
- 給模型的：直接力推白球，角度 16°，力道 278.6（05 用真實球桌物理規劃，規劃要碰邊）。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static.*
- 畫面裡發生什麼：白撞紅，紅往左下撞黃（接力），很清楚。
- 驗證器：順序成功 ✓；A 誤差 12.7°、B 誤差 52°。
- 備註：推法（16°）、caption、seed 都和 S7（07 B2v2）相同，只差力道（278.6 vs 400）。兩支的像素差 1.62，和 S10/S13 這組重播差不多（同一算法 1.65），可以視為同一支影片。

### S17　09 B2orig pool5 seed 1
- 檔案：`09_alt_goal/outputs/B2orig/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.42_0.71__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_110.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_1.mp4`
- 給模型的：直接力推白球，角度 110°，力道 400。這是 07 第一批（不准碰邊）替你原本的目標找的最佳努力推法，09 拿來當對照。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the right. The camera is static.*
- 畫面裡發生什麼：白撞棕，棕往右撞藍綠（接力）。S18 同樣的輸入換 seed 2，也成功。
- 驗證器：兩支都順序成功 ✓。S17 A 1.4°、B 22.7°（方向也對）；S18 A 151°、B 18.1°，你說「有點糊掉」但算成功。
- 備註：兩支像素差 4.6，換 seed 的差異比一般大。pool5 在 07 的兩個推法（163°、101°）都失敗，110° 卻兩個 seed 都成功。

### S18　09 B2orig pool5 seed 2
- 檔案：`09_alt_goal/outputs/B2orig/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.42_0.71__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_110.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_2.mp4`
- 和 S17 同一個輸入，只換 seed（說明見 S17）。你說「有點糊掉」但算成功。
- 驗證器：順序成功 ✓；A 151°、B 18.1°。

### S19　09 B2alt pool5 seed 0
- 檔案：`09_alt_goal/outputs/B2alt/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.42_0.71__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_96.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`（你看的是第 20 步預覽）
- 給模型的：直接力推白球，角度 96°，力道 400。目標先改成「做得到、離你原本最近」的一組（A 129.8°、B 68.4°，開侖），再規劃。
- caption：*A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper left. Then the cue ball glances off and hits the teal ball, which moves toward the top of the frame. The camera is static.*
- 畫面裡發生什麼：白撞棕，白再往右上撞藍綠（開侖）。
- 驗證器：順序成功 ✓；對你原本的目標，A 差 117°、B 差 39°（替代目標本來就和原目標不同）。
- 備註：seed 1 你判失敗，所以這個推法是 1/2。

### S20　11 GF-WM main pool7 seed 0
- 檔案：`11_wm_plan/outputs/main/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_391.4__prj_angle_138.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4`（你看的是第 20 步預覽）
- 給模型的：直接力推白球，角度 138°（GF-WM 挑的），力道 391.4。
- caption：*A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static.*（和 10 一字不差）
- 畫面裡發生什麼：白撞黃（黃幾乎沒動），白球轉去撞紅，紅往左。caption 寫接力，影片演開侖。
- 驗證器：順序成功 ✓；A 172°（黃幾乎沒動，方向量不準）、B 18.9°。
- 備註：和 S11（10，131°）像素差 2.1；和 S15（同推法，只換 B 的方向詞）2.7。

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
