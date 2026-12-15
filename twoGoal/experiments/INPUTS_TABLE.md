# 每個實驗的輸入（自動產生，`dump_inputs.py`）

角度：度，畫面座標、y 向上（0° = 往右、90° = 往畫面上方、180° = 往左、270° = 往下）。
「母球推的角度 / 力道」= 直接力（projectile force）；「光點角度 / 力道」= 目標力（goal force，畫在 A 或 B 上的光點）。— 表示沒有用。

## 01_baseline：baseline：單一箭頭

| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |
|---|---|---|---|---|---|---|
| pool1_arrowA_goal.csv | — | — | 353.4 | 100.0 | (292, 202) | A cue stick strikes the yellow ball once. As a result, the red ball moves to the right, and the white ball moves to the right. The camera is static. |
| pool1_arrowA_order.csv | — | — | 353.4 | 100.0 | (292, 202) | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and then the white ball is hit. The camera is static. |
| pool1_arrowB_goal.csv | — | — | 353.4 | 100.0 | (680, 157) | A cue stick strikes the yellow ball once. As a result, the red ball moves to the right, and the white ball moves to the right. The camera is static. |
| pool1_arrowB_order.csv | — | — | 353.4 | 100.0 | (680, 157) | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and then the white ball is hit. The camera is static. |
| pool2_arrowA_goal.csv | — | — | 28.5 | 100.0 | (620, 242) | A cue stick strikes the white cue ball once. As a result, the red ball to the upper right of the cue ball moves to the upper right, and the green ball moves to the upper left. The camera is static. |
| pool2_arrowA_order.csv | — | — | 28.5 | 100.0 | (620, 242) | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and then the green ball is hit. The camera is static. |
| pool2_arrowB_goal.csv | — | — | 118.7 | 100.0 | (497, 380) | A cue stick strikes the white cue ball once. As a result, the red ball to the upper right of the cue ball moves to the upper right, and the green ball moves to the upper left. The camera is static. |
| pool2_arrowB_order.csv | — | — | 118.7 | 100.0 | (497, 380) | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and then the green ball is hit. The camera is static. |
| pool3_arrowA_goal.csv | — | — | 24.0 | 100.0 | (740, 284) | A cue stick strikes the white cue ball once. As a result, the yellow ball moves to the upper right, and the red ball moves to the lower left. The camera is static. |
| pool3_arrowA_order.csv | — | — | 24.0 | 100.0 | (740, 284) | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and then the red ball is hit. The camera is static. |
| pool3_arrowB_goal.csv | — | — | 216.5 | 100.0 | (332, 248) | A cue stick strikes the white cue ball once. As a result, the yellow ball moves to the upper right, and the red ball moves to the lower left. The camera is static. |
| pool3_arrowB_order.csv | — | — | 216.5 | 100.0 | (332, 248) | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and then the red ball is hit. The camera is static. |
| pool4_arrowA_goal.csv | — | — | 352.0 | 100.0 | (622, 266) | A cue stick strikes the white cue ball once. As a result, the blue ball moves to the right, and the yellow ball moves toward the top of the frame. The camera is static. |
| pool4_arrowA_order.csv | — | — | 352.0 | 100.0 | (622, 266) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and then the yellow ball is hit. The camera is static. |
| pool4_arrowB_goal.csv | — | — | 81.9 | 100.0 | (587, 382) | A cue stick strikes the white cue ball once. As a result, the blue ball moves to the right, and the yellow ball moves toward the top of the frame. The camera is static. |
| pool4_arrowB_order.csv | — | — | 81.9 | 100.0 | (587, 382) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and then the yellow ball is hit. The camera is static. |
| pool5_arrowA_goal.csv | — | — | 31.0 | 100.0 | (353, 343) | A cue stick strikes the white cue ball once. As a result, the brown ball moves to the upper right, and the teal ball moves to the upper right. The camera is static. |
| pool5_arrowA_order.csv | — | — | 31.0 | 100.0 | (353, 343) | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and then the teal ball is hit. The camera is static. |
| pool5_arrowB_goal.csv | — | — | 28.3 | 100.0 | (439, 389) | A cue stick strikes the white cue ball once. As a result, the brown ball moves to the upper right, and the teal ball moves to the upper right. The camera is static. |
| pool5_arrowB_order.csv | — | — | 28.3 | 100.0 | (439, 389) | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and then the teal ball is hit. The camera is static. |
| pool6b_arrowA_goal.csv | — | — | 177.5 | 100.0 | (295, 317) | Another cue stick strikes the white cue ball once. As a result, the green ball on the left moves to the left, and the black ball moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_arrowA_order.csv | — | — | 177.5 | 100.0 | (295, 317) | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and then the black ball is hit. The cue stick lying on the table stays still. The camera is static. |
| pool6b_arrowB_goal.csv | — | — | 177.4 | 100.0 | (64, 328) | Another cue stick strikes the white cue ball once. As a result, the green ball on the left moves to the left, and the black ball moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_arrowB_order.csv | — | — | 177.4 | 100.0 | (64, 328) | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and then the black ball is hit. The cue stick lying on the table stays still. The camera is static. |
| pool7_arrowA_goal.csv | — | — | 159.5 | 100.0 | (381, 408) | A cue stick strikes the white cue ball next to the player's hand once. As a result, the yellow ball moves to the left, and the red ball moves to the left. The camera is static. |
| pool7_arrowA_order.csv | — | — | 159.5 | 100.0 | (381, 408) | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and then the red ball is hit. The camera is static. |
| pool7_arrowB_goal.csv | — | — | 159.5 | 100.0 | (286, 444) | A cue stick strikes the white cue ball next to the player's hand once. As a result, the yellow ball moves to the left, and the red ball moves to the left. The camera is static. |
| pool7_arrowB_order.csv | — | — | 159.5 | 100.0 | (286, 444) | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and then the red ball is hit. The camera is static. |
| pool8_arrowA_goal.csv | — | — | 215.3 | 100.0 | (659, 289) | A cue stick strikes the white cue ball once. As a result, the red ball moves to the lower left, and the yellow ball moves to the lower left. The camera is static. |
| pool8_arrowA_order.csv | — | — | 215.3 | 100.0 | (659, 289) | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the yellow ball is hit. The camera is static. |
| pool8_arrowB_goal.csv | — | — | 215.3 | 100.0 | (331, 56) | A cue stick strikes the white cue ball once. As a result, the red ball moves to the lower left, and the yellow ball moves to the lower left. The camera is static. |
| pool8_arrowB_order.csv | — | — | 215.3 | 100.0 | (331, 56) | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the yellow ball is hit. The camera is static. |

## 02_dual：dual：兩個光點

| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |
|---|---|---|---|---|---|---|
| pool1_dual_goal.csv | — | — | 353.4 | 100.0 | (292, 202) | A cue stick strikes the yellow ball once. As a result, the red ball moves to the right, and the white ball moves to the right. The camera is static. |
| pool1_dual_goal.csv | — | — | 353.4 | 100.0 | (680, 157) | A cue stick strikes the yellow ball once. As a result, the red ball moves to the right, and the white ball moves to the right. The camera is static. |
| pool1_dual_order.csv | — | — | 353.4 | 100.0 | (292, 202) | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and then the white ball is hit. The camera is static. |
| pool1_dual_order.csv | — | — | 353.4 | 100.0 | (680, 157) | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and then the white ball is hit. The camera is static. |
| pool2_dual_goal.csv | — | — | 28.5 | 100.0 | (620, 242) | A cue stick strikes the white cue ball once. As a result, the red ball to the upper right of the cue ball moves to the upper right, and the green ball moves to the upper left. The camera is static. |
| pool2_dual_goal.csv | — | — | 118.7 | 100.0 | (497, 380) | A cue stick strikes the white cue ball once. As a result, the red ball to the upper right of the cue ball moves to the upper right, and the green ball moves to the upper left. The camera is static. |
| pool2_dual_order.csv | — | — | 28.5 | 100.0 | (620, 242) | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and then the green ball is hit. The camera is static. |
| pool2_dual_order.csv | — | — | 118.7 | 100.0 | (497, 380) | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and then the green ball is hit. The camera is static. |
| pool3_dual_goal.csv | — | — | 24.0 | 100.0 | (740, 284) | A cue stick strikes the white cue ball once. As a result, the yellow ball moves to the upper right, and the red ball moves to the lower left. The camera is static. |
| pool3_dual_goal.csv | — | — | 216.5 | 100.0 | (332, 248) | A cue stick strikes the white cue ball once. As a result, the yellow ball moves to the upper right, and the red ball moves to the lower left. The camera is static. |
| pool3_dual_order.csv | — | — | 24.0 | 100.0 | (740, 284) | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and then the red ball is hit. The camera is static. |
| pool3_dual_order.csv | — | — | 216.5 | 100.0 | (332, 248) | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and then the red ball is hit. The camera is static. |
| pool4_dual_goal.csv | — | — | 352.0 | 100.0 | (622, 266) | A cue stick strikes the white cue ball once. As a result, the blue ball moves to the right, and the yellow ball moves toward the top of the frame. The camera is static. |
| pool4_dual_goal.csv | — | — | 81.9 | 100.0 | (587, 382) | A cue stick strikes the white cue ball once. As a result, the blue ball moves to the right, and the yellow ball moves toward the top of the frame. The camera is static. |
| pool4_dual_order.csv | — | — | 352.0 | 100.0 | (622, 266) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and then the yellow ball is hit. The camera is static. |
| pool4_dual_order.csv | — | — | 81.9 | 100.0 | (587, 382) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and then the yellow ball is hit. The camera is static. |
| pool4chain_dual_goal.csv | — | — | 107.0 | 100.0 | (622, 266) | A cue stick strikes the white cue ball once. As a result, the blue ball moves toward the top of the frame, and the yellow ball moves toward the top of the frame. The camera is static. |
| pool4chain_dual_goal.csv | — | — | 107.0 | 100.0 | (587, 382) | A cue stick strikes the white cue ball once. As a result, the blue ball moves toward the top of the frame, and the yellow ball moves toward the top of the frame. The camera is static. |
| pool4chain_dual_order.csv | — | — | 107.0 | 100.0 | (622, 266) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and then the yellow ball is hit. The camera is static. |
| pool4chain_dual_order.csv | — | — | 107.0 | 100.0 | (587, 382) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and then the yellow ball is hit. The camera is static. |
| pool5_dual_goal.csv | — | — | 31.0 | 100.0 | (353, 343) | A cue stick strikes the white cue ball once. As a result, the brown ball moves to the upper right, and the teal ball moves to the upper right. The camera is static. |
| pool5_dual_goal.csv | — | — | 28.3 | 100.0 | (439, 389) | A cue stick strikes the white cue ball once. As a result, the brown ball moves to the upper right, and the teal ball moves to the upper right. The camera is static. |
| pool5_dual_order.csv | — | — | 31.0 | 100.0 | (353, 343) | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and then the teal ball is hit. The camera is static. |
| pool5_dual_order.csv | — | — | 28.3 | 100.0 | (439, 389) | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and then the teal ball is hit. The camera is static. |
| pool6b_dual_goal.csv | — | — | 177.5 | 100.0 | (295, 317) | Another cue stick strikes the white cue ball once. As a result, the green ball on the left moves to the left, and the black ball moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_dual_goal.csv | — | — | 177.4 | 100.0 | (64, 328) | Another cue stick strikes the white cue ball once. As a result, the green ball on the left moves to the left, and the black ball moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_dual_order.csv | — | — | 177.5 | 100.0 | (295, 317) | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and then the black ball is hit. The cue stick lying on the table stays still. The camera is static. |
| pool6b_dual_order.csv | — | — | 177.4 | 100.0 | (64, 328) | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and then the black ball is hit. The cue stick lying on the table stays still. The camera is static. |
| pool7_dual_goal.csv | — | — | 159.5 | 100.0 | (381, 408) | A cue stick strikes the white cue ball next to the player's hand once. As a result, the yellow ball moves to the left, and the red ball moves to the left. The camera is static. |
| pool7_dual_goal.csv | — | — | 159.5 | 100.0 | (286, 444) | A cue stick strikes the white cue ball next to the player's hand once. As a result, the yellow ball moves to the left, and the red ball moves to the left. The camera is static. |
| pool7_dual_order.csv | — | — | 159.5 | 100.0 | (381, 408) | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and then the red ball is hit. The camera is static. |
| pool7_dual_order.csv | — | — | 159.5 | 100.0 | (286, 444) | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and then the red ball is hit. The camera is static. |
| pool8_dual_goal.csv | — | — | 215.3 | 100.0 | (659, 289) | A cue stick strikes the white cue ball once. As a result, the red ball moves to the lower left, and the yellow ball moves to the lower left. The camera is static. |
| pool8_dual_goal.csv | — | — | 215.3 | 100.0 | (331, 56) | A cue stick strikes the white cue ball once. As a result, the red ball moves to the lower left, and the yellow ball moves to the lower left. The camera is static. |
| pool8_dual_order.csv | — | — | 215.3 | 100.0 | (659, 289) | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the yellow ball is hit. The camera is static. |
| pool8_dual_order.csv | — | — | 215.3 | 100.0 | (331, 56) | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the yellow ball is hit. The camera is static. |

## 03_dual_new_prompt：dual + 路徑 caption

| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |
|---|---|---|---|---|---|---|
| pool1_dualnew.csv | — | — | 221.0 | 100.0 | (292, 202) | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and then the yellow ball keeps rolling and hits the white ball. The camera is static. |
| pool1_dualnew.csv | — | — | 348.3 | 100.0 | (680, 157) | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and then the yellow ball keeps rolling and hits the white ball. The camera is static. |
| pool2_dualnew.csv | — | — | 28.5 | 100.0 | (620, 242) | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of it first, and then the cue ball glances off and hits the green ball. The camera is static. |
| pool2_dualnew.csv | — | — | 118.7 | 100.0 | (497, 380) | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of it first, and then the cue ball glances off and hits the green ball. The camera is static. |
| pool3_dualnew.csv | — | — | 24.0 | 100.0 | (740, 284) | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, then bounces off the cushion near the corner, and then hits the red ball. The camera is static. |
| pool3_dualnew.csv | — | — | 216.5 | 100.0 | (332, 248) | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, then bounces off the cushion near the corner, and then hits the red ball. The camera is static. |
| pool4_dualnew.csv | — | — | 352.0 | 100.0 | (622, 266) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and then the cue ball glances off and hits the yellow ball. The camera is static. |
| pool4_dualnew.csv | — | — | 81.9 | 100.0 | (587, 382) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and then the cue ball glances off and hits the yellow ball. The camera is static. |
| pool5_dualnew.csv | — | — | 31.0 | 100.0 | (353, 343) | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and then the brown ball rolls on and hits the teal ball. The camera is static. |
| pool5_dualnew.csv | — | — | 28.3 | 100.0 | (439, 389) | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and then the brown ball rolls on and hits the teal ball. The camera is static. |
| pool6b_dualnew.csv | — | — | 177.5 | 100.0 | (295, 317) | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and then the green ball rolls on and hits the black ball. The cue stick lying on the table stays still. The camera is static. |
| pool6b_dualnew.csv | — | — | 177.4 | 100.0 | (64, 328) | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and then the green ball rolls on and hits the black ball. The cue stick lying on the table stays still. The camera is static. |
| pool7_dualnew.csv | — | — | 159.5 | 100.0 | (381, 408) | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and then the yellow ball rolls on and hits the red ball. The camera is static. |
| pool7_dualnew.csv | — | — | 159.5 | 100.0 | (286, 444) | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and then the yellow ball rolls on and hits the red ball. The camera is static. |
| pool8_dualnew.csv | — | — | 215.3 | 100.0 | (659, 289) | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the red ball rolls on and hits the yellow ball. The camera is static. |
| pool8_dualnew.csv | — | — | 215.3 | 100.0 | (331, 56) | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and then the red ball rolls on and hits the yellow ball. The camera is static. |

## 05_plan_to_video：規劃 → 影片（B1 目標力 / B2 直接力）

| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |
|---|---|---|---|---|---|---|
| pool1_B1.csv | — | — | 228.6 | 300.0 | (292, 202) | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the lower left and hits the white ball, which moves to the right. The camera is static. |
| pool1_B2.csv | 219.5 | 60.7 | — | — | — | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the lower left and hits the white ball, which moves to the right. The camera is static. |
| pool2_B1.csv | — | — | 29.1 | 300.0 | (620, 242) | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static. |
| pool2_B2.csv | 290.5 | 111.6 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static. |
| pool3_B1.csv | — | — | 33.5 | 300.0 | (740, 284) | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right and hits the red ball, which moves to the lower left. The camera is static. |
| pool3_B2.csv | 22.5 | 117.3 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right and hits the red ball, which moves to the lower left. The camera is static. |
| pool4_B1.csv | — | — | 354.1 | 300.0 | (622, 266) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static. |
| pool4_B2.csv | 26.5 | 211.2 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static. |
| pool5_B1.csv | — | — | 30.4 | 60.0 | (353, 343) | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static. |
| pool5_B2.csv | 110.5 | 186.7 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static. |
| pool6b_B1.csv | — | — | 178.1 | 125.9 | (295, 317) | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_B2.csv | 120.0 | 126.0 | — | — | — | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool7_B1.csv | — | — | 158.9 | 60.0 | (381, 408) | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static. |
| pool7_B2.csv | 129.5 | 70.6 | — | — | — | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static. |
| pool8_B1.csv | — | — | 215.8 | 268.4 | (659, 289) | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static. |
| pool8_B2.csv | 16.0 | 278.6 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static. |

## 06_force_calibration：力道校準

| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |
|---|---|---|---|---|---|---|
| pool4_direct_F100.csv | 26.5 | 100 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool4_direct_F200.csv | 26.5 | 200 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool4_direct_F30.csv | 26.5 | 30 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool4_direct_F300.csv | 26.5 | 300 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool4_direct_F400.csv | 26.5 | 400 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool4_goal_F200.csv | — | — | 354.1 | 200 | (622, 266) | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool4_goal_F400.csv | — | — | 354.1 | 400 | (622, 266) | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool4_goal_F60.csv | — | — | 354.1 | 60 | (622, 266) | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool7_direct_F100.csv | 129.5 | 100 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool7_direct_F200.csv | 129.5 | 200 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool7_direct_F30.csv | 129.5 | 30 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool7_direct_F300.csv | 129.5 | 300 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool7_direct_F400.csv | 129.5 | 400 | — | — | — | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool7_goal_F200.csv | — | — | 158.9 | 200 | (381, 408) | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool7_goal_F400.csv | — | — | 158.9 | 400 | (381, 408) | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |
| pool7_goal_F60.csv | — | — | 158.9 | 60 | (381, 408) | A cue stick strikes the white cue ball once. The balls roll across the table. The camera is static. |

## 07_plan_v2：規劃器 v2（B2v2、B2naive、B1v2、B1delay）

| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |
|---|---|---|---|---|---|---|
| pool1_B1delay.csv | — | — | 352.7 | 317.9 | (292, 202)（光點延後到第 31 幀） | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the right and hits the white ball, which moves to the right. The camera is static. |
| pool1_B1v2.csv | — | — | 352.7 | 317.9 | (292, 202) | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the right and hits the white ball, which moves to the right. The camera is static. |
| pool1_B2naive.csv | 221.7 | 400.0 | — | — | — | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the right and hits the white ball, which moves to the right. The camera is static. |
| pool1_B2v2.csv | 189.5 | 400.0 | — | — | — | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the right and hits the white ball, which moves to the right. The camera is static. |
| pool2_B1delay.csv | — | — | 28.9 | 347.2 | (620, 242)（光點延後到第 16 幀） | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static. |
| pool2_B1v2.csv | — | — | 28.9 | 347.2 | (620, 242) | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static. |
| pool2_B2naive.csv | 41.6 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static. |
| pool2_B2v2.csv | 290.5 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static. |
| pool3_B1delay.csv | — | — | 33.4 | 400.0 | (740, 284)（光點延後到第 8 幀） | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right and hits the red ball, which moves to the lower left. The camera is static. |
| pool3_B1v2.csv | — | — | 33.4 | 400.0 | (740, 284) | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right and hits the red ball, which moves to the lower left. The camera is static. |
| pool3_B2naive.csv | 24.1 | 235.1 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right and hits the red ball, which moves to the lower left. The camera is static. |
| pool3_B2v2.csv | 22.5 | 235.1 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right and hits the red ball, which moves to the lower left. The camera is static. |
| pool4_B1delay.csv | — | — | 351.6 | 310.7 | (622, 266)（光點延後到第 16 幀） | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static. |
| pool4_B1v2.csv | — | — | 351.6 | 310.7 | (622, 266) | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static. |
| pool4_B2naive.csv | 21.6 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static. |
| pool4_B2v2.csv | 27.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static. |
| pool5_B1delay.csv | — | — | 31.4 | 30.0 | (353, 343)（光點延後到第 36 幀） | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static. |
| pool5_B1v2.csv | — | — | 31.4 | 30.0 | (353, 343) | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static. |
| pool5_B2naive.csv | 101.2 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static. |
| pool5_B2v2.csv | 163.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static. |
| pool6b_B1delay.csv | — | — | 178.1 | 126.9 | (295, 317)（光點延後到第 8 幀） | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_B1v2.csv | — | — | 178.1 | 126.9 | (295, 317) | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_B2naive.csv | 130.3 | 400.0 | — | — | — | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_B2v2.csv | 120.0 | 400.0 | — | — | — | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool7_B1delay.csv | — | — | 158.9 | 30.0 | (381, 408)（光點延後到第 7 幀） | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static. |
| pool7_B1v2.csv | — | — | 158.9 | 30.0 | (381, 408) | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static. |
| pool7_B2naive.csv | 134.5 | 391.4 | — | — | — | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static. |
| pool7_B2v2.csv | 129.5 | 391.4 | — | — | — | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static. |
| pool8_B1delay.csv | — | — | 215.9 | 270.4 | (659, 289)（光點延後到第 19 幀） | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static. |
| pool8_B1v2.csv | — | — | 215.9 | 270.4 | (659, 289) | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static. |
| pool8_B2naive.csv | 328.9 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static. |
| pool8_B2v2.csv | 16.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static. |

## 09_alt_goal：替代目標

| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |
|---|---|---|---|---|---|---|
| pool5_B2alt.csv | 96.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper left. Then the cue ball glances off and hits the teal ball, which moves toward the top of the frame. The camera is static. |
| pool5_B2orig.csv | 110.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the right. The camera is static. |
| pool6b_B2alt.csv | 140.0 | 400.0 | — | — | — | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves toward the top of the frame. Then the cue ball glances off and hits the black ball, which moves to the upper left. The cue stick lying on the table stays still. The camera is static. |

## 10_learned_planner/videos：學習式規劃器（L0、L1）

| 檔案 | 母球推的角度 | 力道 | 光點角度 | 光點力道 | 光點畫在哪 (x, y) | caption |
|---|---|---|---|---|---|---|
| pool1_L0.csv | 223.0 | 400.0 | — | — | — | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the right and hits the white ball, which moves to the right. The camera is static. |
| pool1_L1.csv | 220.0 | 400.0 | — | — | — | A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the right and hits the white ball, which moves to the right. The camera is static. |
| pool2_L0.csv | 46.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static. |
| pool2_L1.csv | 44.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static. |
| pool3_L0.csv | 16.0 | 235.1 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right and hits the red ball, which moves to the lower left. The camera is static. |
| pool3_L1.csv | 26.0 | 235.1 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right and hits the red ball, which moves to the lower left. The camera is static. |
| pool4_L0.csv | 26.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static. |
| pool4_L1.csv | 28.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static. |
| pool5_L0.csv | 211.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static. |
| pool5_L1.csv | 162.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static. |
| pool6b_L0.csv | 121.0 | 400.0 | — | — | — | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool6b_L1.csv | 132.0 | 400.0 | — | — | — | Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static. |
| pool7_L0.csv | 131.0 | 391.4 | — | — | — | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static. |
| pool7_L1.csv | 128.0 | 391.4 | — | — | — | A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static. |
| pool8_L0.csv | 15.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static. |
| pool8_L1.csv | 324.0 | 400.0 | — | — | — | A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static. |

