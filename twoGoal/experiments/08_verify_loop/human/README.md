# 真人評分（2026-12-04，使用者親自看影片）

使用者看完影片後，列出「成功或還不錯」的 11 項（第 7 項是整個 pool8 資料夾 = 2 支）。
`compare_user_review.py` 把使用者的判斷記成 `user_review.csv`，並用驗證器重判同一支影片來對照。
**沒列到的影片不代表使用者判為失敗**（可能沒看）。

| # | 影片 | 使用者 | 驗證器 @45° | A 誤差 | B 誤差 | 一致？ | 看縮圖的說明（`strips/`） |
|---|---|---|---|---|---|---|---|
| 1 | 07 B1v2 pool4 s2 | 成功 | ✗ | 140° | 44° | ✗ | 白撞藍後自己往上撞黃（開侖），黃往上方（B 對）；藍幾乎沒往右走 |
| 2 | 02 dual order pool8 | 成功 | ✗ | 118° | 0.8° | ✗ | 白撞紅，紅幾乎沒動；白偏出去撞黃，黃往左下（B 對） |
| 3 | 03 dualnew pool8 | 成功 | ✗ | — | 14° | ✗ | 同上；紅沒動，所以驗證器判「A 沒被撞」 |
| 4 | 05 B1 pool8 | 成功 | ✓ | 20° | 13° | ✓ | |
| 5 | 05 B2 pool7 | 成功 | ✓ | 2° | 7° | ✓ | |
| 6 | 07 B2v2 pool7 s2 | 不完全對但有趣 → 使用者：先算對 | ✓（@20° ✗） | 30° | 6° | 部分 | **和 #9 是同一支影片**（08 E1b 用相同輸入重新生成，逐像素相同） |
| 7 | 07 pool8 B2v2 | 成功（使用者確認） | ✗ | 12° | 52° | ✗ | 紅往左下撞黃（接力對），黃的方向偏 52° |
| 7 | 07 pool8 B2naive | 成功（使用者確認） | ✗ | 114° | 60° | ✗ | 白撞紅後紅消失（幻覺），白往右；黃之後自己動 |
| 8 | 07 B2naive pool2 | 成功 | ✓ | 10° | 12° | ✓ | |
| 9 | 08 preview_B2v2 pool7 s2 | 成功 | ✓（@20° ✗） | 30° | 6° | ✓ | 同 #6 |
| 10 | 10 L pool2 46°（第 20 步預覽） | 有點糊但算成功 | ✓ | 7.5° | 5.5° | ✓ | 學習式規劃器的第一支成功 |
| 11 | 10 L pool1 220° | 路線很好，再大力一點就成功 | ✗ | 127° | — | （接近） | 黃撞紅，**紅往右朝白球走**（像 caption 寫的接力），但停在中間 |

## 發現
1. **使用者和驗證器的「成功」定義不同。** #1、#2、#3（和 #7）的共同點：母球先碰 A、B 之後被撞而且 B 的方向對，但 A 自己的方向不對或幾乎沒動。使用者算成功，驗證器（要求 A、B 方向都對）算失敗。
2. #6 和 #9 是同一支影片，判斷卻不同（部分 vs 成功），需要統一。
3. #11：推的方向 220°（朝紅球中心，物理上紅球應該往左下），影片裡的紅球卻往右走向白球，和 07 的 pool1 caption（"the red ball moves to the right and hits the white ball"）一致。**caption 可能比推的方向更能決定 A 的走向**。另外 06 顯示力道對距離幾乎沒作用，「推大力一點」不一定有用。

## 使用者的回覆（12/04）與成功定義
1. 成功 = **順序對**：母球先碰 A，之後 B 被撞。
2. #6（= #9）先算成功。
3. 第 7 項 pool8 資料夾的兩支都算成功。（第三輪改判：B2naive 那支沒有成功，見下面）
4. pool1 不改設計；「只要兩顆球都有撞到、看起來合理就好」。**不要求 A、B 的方向。**

驗證器加了這個定義（`verifier.py` 的 `seq_ok`）：
- 母球最先動；
- B 開始動之前，母球曾碰到 A（球心距離 < 2.6r；A 不一定要動）；
- B 有動，而且 B 開始動時，母球或 A 在 B 旁邊（B 是被撞的）。

在你看過、判過成敗的 19 支上，和你的判斷 15/19 一致。不一致的有 4 支，其中 3 支是驗證器多判成功：
- 07 B2v2 pool1：紅球約第 56 幀輕碰到白球（白球只動 42 px），之後紅球消失，驗證器判成功，你判失敗。
- 07 B2naive pool5、07 B2naive pool7（12/06 第五輪）：驗證器判成功，你判失敗。
- 11 pair pool7（12/05 第四輪）：驗證器判 B 不是被撞的，你判成功。

## 第三輪（12/04，你重看 07 的資料夾）
| # | 影片 | 你說的 | 記錄 |
|---|---|---|---|
| 7 | 07 B2naive pool8 | 「沒有成功啊」 | 從成功改成**失敗**（S8 撤回） |
| 15 | 07 B2v2 pool1 | 「我剛剛去看 沒有成功」 | **失敗**（驗證器原本判成功） |

- 「08 不怎麼成功」「10 看起來好像是目前最好的」記在 `../../GUIDE.md` 的 08、10 和 `../../SUCCESS_VIDEOS.md`。
- `07_plan_v2/outputs/pool4/`、`pool7/` 第一批的影片原本是捷徑（symlink），12/04 已換成真的檔案。

## 第四輪（12/05，實驗 11）
| # | 影片 | 你說的 | 記錄 |
|---|---|---|---|
| 16 | 11 pair pool2（推 47°，B 換成往右上） | 「這幾隻也都跑的不錯」 | **成功**（驗證器也判成功） |
| 17 | 11 pair pool7（推 138°，B 換成往上） | 同上 | **成功**（驗證器判失敗：沒抓到 B 被撞） |

- 11 main pool7（自動判成功）、caption 對照 3 支（自動判失敗）你還沒看。

## 第五輪（12/06，你重看 07 的資料夾）
| # | 影片 | 你說的 | 記錄 |
|---|---|---|---|
| 18 | 07 B2naive pool7 | 「`outputs/pool7/B2naive` 沒有成功」 | **失敗**（驗證器原本判成功；之前文件誤算成成功） |
| 19 | 07 B2naive pool5 | 「`outputs/pool5` 沒有成功」 | **失敗**（驗證器原本判成功；之前文件誤算成成功） |
| 20 | 07 B2v2 pool5 | 同上（整個資料夾） | **失敗**（驗證器也判失敗） |

- 你問「為何在 success video、guide 裡面說有成功」：那幾張統計表把「驗證器自動判成功、你還沒看過」的影片也算成成功，只用 ★ 區分，沒有分開列。已改成「你確認 / 自動 / 你判失敗」分開的欄位。

所有影片重新評分：`../results/rescore_all.md`（`rescore_all.py`）。「最終」欄位的規則是：你看過的用你的判斷，其他用自動判斷。

## 自動判成功、你還沒看過的影片（12/06 整理，11 支，請確認）

**注意**：驗證器偏樂觀。你看過的 19 支裡，它有 3 支判成功、你判失敗（07 B2v2 pool1、B2naive pool5、B2naive pool7）。所以這 11 支在你確認前，文件裡都標成「自動」，不算進確認過的成功。

縮圖：`strips/auto_new_1.jpg`～`auto_new_3.jpg`。路徑相對於 `twoGoal/experiments/`。

| 影片 | 檔案 | 縮圖看起來 |
|---|---|---|
| 01 arrowB_order pool5 s0 | `01_baseline/outputs/order/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.53_0.81__prj_mass_-1.0__tgt_mass_-1.0__prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_100.0__tgt_indirect_angle_28.3__seed_0.mp4` | 白往上經過棕旁邊，再到藍綠旁邊；棕幾乎沒動，不確定有沒有真的碰到 |
| 02 dual_order pool5 s0 | `02_dual/outputs/order/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.42_0.71__prj_mass_-1.0__tgt_mass_-1.0__prj_force_-1.0__prj_angle_-1.0__tgt_indirect_force_100.0__tgt_indirect_angle_31.0__goal2_0.53_0.81_100.0_28.3__seed_0.mp4` | 同上 |
| 05 B2 pool8 s0 | `05_plan_to_video/outputs/B2/step-3000_pool8__prj_coords_0.52_0.88__tgt_coords_0.79_0.60__prj_mass_-1.0__tgt_mass_-1.0__prj_force_278.6__prj_angle_16.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4` | 白撞紅，紅往左下撞黃（接力），很清楚 |
| 07 B2v2 pool7 s0 | `07_plan_v2/outputs/pool7/B2v2/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_391.4__prj_angle_129.5__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4` | 球很小、靠近上緣，縮圖看不清楚；和你確認過的 s2 同一個推法 |
| 07 B2v2 pool7 s1 | `07_plan_v2/outputs/pool7/B2v2/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_391.4__prj_angle_129.5__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_1.mp4` | 球很小、靠近上緣，縮圖看不清楚；和你確認過的 s2 同一個推法 |
| 09 B2alt pool5 s0 | `09_alt_goal/outputs/B2alt/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.42_0.71__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_96.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4` | 白撞棕，白再往右上撞藍綠（開侖），合理 |
| 09 B2alt pool5 s1 | `09_alt_goal/outputs/B2alt/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.42_0.71__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_96.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_1.mp4` | 白撞棕後往右，藍綠往上出框；不確定 |
| 09 B2orig pool5 s1 | `09_alt_goal/outputs/B2orig/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.42_0.71__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_110.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_1.mp4` | 白撞棕，棕往右撞藍綠（接力），合理 |
| 09 B2orig pool5 s2 | `09_alt_goal/outputs/B2orig/step-3000_pool5__prj_coords_0.48_0.19__tgt_coords_0.42_0.71__prj_mass_-1.0__tgt_mass_-1.0__prj_force_400.0__prj_angle_110.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_2.mp4` | 白撞棕，棕往右撞藍綠（接力），合理 |
| 10 L pool7 s0 | `10_learned_planner/videos/outputs/pool7/L/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_391.4__prj_angle_128.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4` | 白撞黃，之後白球變成一顆橘球往左上滾到紅球旁邊（變色幻覺），和 S11 幾乎一樣 |
| 11 main pool7 s0 | `11_wm_plan/outputs/main/step-3000_pool7__prj_coords_0.60_0.60__tgt_coords_0.46_0.85__prj_mass_-1.0__tgt_mass_-1.0__prj_force_391.4__prj_angle_138.0__tgt_indirect_force_-1.0__tgt_indirect_angle_-1.0__seed_0.mp4` | 白撞黃（幾乎沒動）後轉去撞紅，紅往左；caption 寫接力，影片演開侖 |

實驗 10 的影片都在 `10_learned_planner/videos/outputs/<場景>/L/`（看 `…-with-prompt.mp4` 比較清楚）。
