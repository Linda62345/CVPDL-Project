# 16 離線測試

## A. B 提早動（B 開始動時母球和 A 都離 B > 8r）

| 影片 | 場景 | 使用者 | B 有動 | B 提早動 | 最近距離/r |
|---|---|---|---|---|---|
| 07 B1v2 | pool4 | 成功 | 1 | 0 | 0.93 |
| 02 dual_order | pool8 | 成功 | 1 | 0 | 1.81 |
| 03 dualnew | pool8 | 成功 | 1 | 0 | 2.08 |
| 05 B1 | pool8 | 成功 | 1 | 0 | 2.19 |
| 05 B2 | pool7 | 成功 | 1 | 0 | 1.43 |
| 07 B2v2 | pool7 | 成功 | 1 | 0 | 1.77 |
| 07 B2v2 | pool8 | 成功 | 1 | 0 | 2.3 |
| 07 B2naive | pool8 | 失敗 | 1 | 1 | 9.69 |
| 07 B2naive | pool2 | 成功 | 1 | 0 | 1.51 |
| 08 preview_B2v2 | pool7 | 成功 | 1 | 0 | 1.77 |
| 10 L | pool2 | 成功 | 1 | 0 | 1.48 |
| 10 L | pool7 | 成功 | 1 | 0 | 1.58 |
| 10 L | pool8 | 成功 | 1 | 0 | 2.3 |
| 10 L | pool2 | 成功 | 1 | 0 | 1.5 |
| 07 B2v2 | pool1 | 失敗 | 1 | 0 | 2.14 |
| 11 pair | pool2 | 成功 | 1 | 0 | 1.5 |
| 11 pair | pool7 | 成功 | 1 | 0 | 7.14 |
| 07 B2naive | pool7 | 失敗 | 1 | 0 | 1.74 |
| 07 B2naive | pool5 | 失敗 | 1 | 0 | 3.34 |
| 07 B2v2 | pool5 | 失敗 | 1 | 0 | 4.37 |
| 01 arrowA_order | pool5 | 失敗 | 1 | 0 | 4.2 |
| 02 dual_order | pool5 | 失敗 | 1 | 0 | 2.59 |
| 09 B2alt | pool5 | 成功 | 1 | 0 | 1.48 |
| 09 B2alt | pool5 | 失敗 | 1 | 0 | 1.69 |
| 09 B2orig | pool5 | 成功 | 1 | 0 | 1.26 |
| 09 B2orig | pool5 | 成功 | 1 | 0 | 1.42 |
| 05 B2 | pool8 | 成功 | 1 | 0 | 2.3 |
| 07 B2v2 | pool7 | 失敗 | 1 | 0 | 1.74 |
| 07 B2v2 | pool7 | 失敗 | 1 | 0 | 1.36 |
| 11 main | pool7 | 成功 | 1 | 0 | 1.29 |
| 01 arrowB_order | pool5 | 失敗 | 1 | 0 | 2.33 |
| 10 L | pool7 | 失敗 | 1 | 0 | 0.47 |
| 09 B2alt | pool6b | 失敗 | 0 | 0 | None |
| 05 B2 | pool6b | 失敗 | 0 | 0 | None |
| 15 r1_pool5 | pool5 | 失敗 | 1 | 0 | 1.89 |
| 15 r1_pool8 | pool8 | 成功 | 1 | 0 | 2.11 |
| 15 r2_pool7 | pool7 | 成功 | 1 | 0 | 3.45 |
| 15 r3_pool3 | pool3 | 成功 | 1 | 0 | 2.14 |
| 15 g1_pool6b | pool6b | 成功 | 1 | 0 | 1.76 |
| 15 g1_pool8 | pool8 | 成功 | 1 | 0 | 2.11 |
| 15 g1_pool2 | pool2 | 成功 | 1 | 0 | 1.61 |

- 誤殺使用者判成功：0；抓到使用者判失敗：1/15

## B. 第 1 段檢查在現有目標力影片上

| 影片 | 場景 | 診斷 | 母球/A 開始動 | 提早距離/r | 切點 | A 量到 | 預測 B |
|---|---|---|---|---|---|---|---|
| g1_pool6b | pool6b | complete_in_stage1 | 0/26 | 2.06 | 43 | None | None |
| g1_pool8 | pool8 | complete_in_stage1 | 6/24 | 2.56 | 41 | None | None |
| g1_pool2 | pool2 | complete_in_stage1 | 5/19 | 2.25 | 37 | None | None |
| g1_pool4 | pool4 | complete_in_stage1 | 4/16 | 2.82 | 33 | None | None |
| g2_pool8 | pool8 | complete_in_stage1 | 6/23 | 2.27 | 39 | None | None |
| g2_pool4 | pool4 | complete_in_stage1 | 7/24 | 1.96 | 41 | None | None |
| g2_pool1 | pool1 | complete_in_stage1 | 0/19 | 2.08 | 35 | None | None |
| g3_pool8 | pool8 | complete_in_stage1 | 14/29 | 2.12 | 45 | None | None |
| g3_pool3 | pool3 | B_early_s1 | 0/20 | 2.38 | 36 | None | None |
| 07 B1v2 0 | pool4 | dir_miss | 7/25 | 2.46 | 42 | 358.1523897340054 | None |
| 07 B1v2 1 | pool4 | complete_in_stage1 | 8/26 | 2.21 | 44 | None | None |
| 07 B1v2 2 | pool4 | complete_in_stage1 | 8/21 | 3.11 | 38 | None | None |
| 07 B1v2 0 | pool7 | early_A | -1/31 | 11.2 | None | None | None |
| 07 B1v2 1 | pool7 | early_A | -1/23 | 11.2 | None | None | None |
| 07 B1v2 2 | pool7 | early_A | -1/22 | 11.25 | None | None | None |

- 診斷分布：complete_in_stage1 10、early_A 3、B_early_s1 1、dir_miss 1
