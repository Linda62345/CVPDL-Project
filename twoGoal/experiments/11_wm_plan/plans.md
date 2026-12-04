# 11 GF-WM 的規劃結果（`plan.py`）

p_full = 順序對而且 A、B 方向都在 45° 內（原始的雙目標成功）；p_seq = 順序對（你的定義）。都是 GF-WM 的預測機率。

## 你原本的箭頭（main）

| 場景 | 目標 A / B | 推的角度 | caption 打法 | p_full | p_seq | 對照：07 B2v2 / 07 B2naive / 10 L 的預測 p_full（影片實際成敗） |
|---|---|---|---|---|---|---|
| pool1 | 221° / 348° | 219° | carom | 0.01 | 0.01 | 07 B2v2 189.5°: 0.00（✗）；07 B2naive 221.7°: 0.00（✗）；10 L 220°: 0.00（✗）；10 L 223°: 0.00（✗） |
| pool2 | 28° / 119° | 47° | carom | 0.25 | 0.32 | 07 B2v2 290.5°: 0.10（✗）；07 B2naive 41.6°: 0.20（✓）；10 L 44°: 0.24（✓）；10 L 46°: 0.26（✓） |
| pool3 | 24° / 216° | 73° | carom | 0.00 | 0.00 | 07 B2v2 22.5°: 0.00（✗）；07 B2naive 24.1°: 0.00（✗）；10 L 16°: 0.00（✗）；10 L 26°: 0.00（✗） |
| pool4 | 352° / 82° | 26° | carom | 0.42 | 0.49 | 07 B2v2 27°: 0.42（✗）；07 B2naive 21.6°: 0.32（✗）；10 L 26°: 0.42（✗）；10 L 28°: 0.38（✗） |
| pool5 | 31° / 28° | 101° | chain | 0.43 | 0.57 | 07 B2v2 163°: 0.23（✗）；07 B2naive 101.2°: 0.43（✓）；10 L 162°: 0.23（✗）；10 L 211°: 0.23（✗） |
| pool6b | 178° / 177° | 132° | chain | 0.26 | 0.31 | 07 B2v2 120°: 0.20（✗）；07 B2naive 130.3°: 0.26（✗）；10 L 121°: 0.21（✗）；10 L 132°: 0.26（✗） |
| pool7 | 160° / 160° | 138° | chain | 0.29 | 0.38 | 07 B2v2 129.5°: 0.29（✓）；07 B2naive 134.5°: 0.30（✓）；10 L 128°: 0.27（✓）；10 L 131°: 0.31（✓） |
| pool8 | 215° / 215° | 317° | chain | 0.19 | 0.23 | 07 B2v2 16°: 0.09（✓）；07 B2naive 328.9°: 0.18（✗）；10 L 15°: 0.09（✓）；10 L 324°: 0.19（✗） |

## 配對（A 不變，只換 B 的箭頭）

| 場景 | B 原本 → 換成 | 推的角度（main → pair） | 推法差 | 打法（main → pair） | pair 的 p_full | p_seq |
|---|---|---|---|---|---|---|
| pool1 | 348° → 270° | 219° → 219° | 0° | carom → carom | 0.01 | 0.01 |
| pool2 | 119° → 45° | 47° → 47° | 0° | carom → carom | 0.21 | 0.32 |
| pool3 | 216° → 135° | 73° → 73° | 0° | carom → carom | 0.00 | 0.00 |
| pool4 | 82° → 0° | 26° → 26° | 0° | carom → carom | 0.31 | 0.49 |
| pool5 | 28° → 315° | 101° → 103° | 2° | chain → carom | 0.39 | 0.62 |
| pool6b | 177° → 90° | 132° → 132° | 0° | chain → carom | 0.24 | 0.38 |
| pool7 | 160° → 90° | 138° → 138° | 0° | chain → carom | 0.35 | 0.51 |
| pool8 | 215° → 315° | 317° → 321° | 4° | chain → carom | 0.16 | 0.27 |

## caption（main）

- pool1：A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the lower left. Then the yellow ball glances off and hits the white ball, which moves to the right. The camera is static.
- pool2：A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper left. The camera is static.
- pool3：A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right. Then the cue ball glances off and hits the red ball, which moves to the lower left. The camera is static.
- pool4：A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves toward the top of the frame. The camera is static.
- pool5：A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right and hits the teal ball, which moves to the upper right. The camera is static.
- pool6b：Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left and hits the black ball, which moves to the left. The cue stick lying on the table stays still. The camera is static.
- pool7：A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left and hits the red ball, which moves to the left. The camera is static.
- pool8：A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left and hits the yellow ball, which moves to the lower left. The camera is static.

## caption（pair）

- pool1：A cue stick strikes the yellow ball once. The yellow ball hits the red ball first, and the red ball moves to the lower left. Then the yellow ball glances off and hits the white ball, which moves toward the bottom of the frame. The camera is static.
- pool2：A cue stick strikes the white cue ball once. The cue ball hits the red ball to the upper right of the cue ball first, and the red ball moves to the upper right. Then the cue ball glances off and hits the green ball, which moves to the upper right. The camera is static.
- pool3：A cue stick strikes the white cue ball once. The cue ball hits the yellow ball first, and the yellow ball moves to the upper right. Then the cue ball glances off and hits the red ball, which moves to the upper left. The camera is static.
- pool4：A cue stick strikes the white cue ball once. The cue ball hits the blue ball first, and the blue ball moves to the right. Then the cue ball glances off and hits the yellow ball, which moves to the right. The camera is static.
- pool5：A cue stick strikes the white cue ball once. The cue ball hits the brown ball first, and the brown ball moves to the upper right. Then the cue ball glances off and hits the teal ball, which moves to the lower right. The camera is static.
- pool6b：Another cue stick strikes the white cue ball once. The cue ball hits the green ball on the left first, and the green ball moves to the left. Then the cue ball glances off and hits the black ball, which moves toward the top of the frame. The cue stick lying on the table stays still. The camera is static.
- pool7：A cue stick strikes the white cue ball next to the player's hand once. The cue ball hits the yellow ball first, and the yellow ball moves to the left. Then the cue ball glances off and hits the red ball, which moves toward the top of the frame. The camera is static.
- pool8：A cue stick strikes the white cue ball once. The cue ball hits the red ball first, and the red ball moves to the lower left. Then the cue ball glances off and hits the yellow ball, which moves to the lower right. The camera is static.
