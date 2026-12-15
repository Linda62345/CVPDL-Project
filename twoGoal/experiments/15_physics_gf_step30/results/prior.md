# 15 第 3 步：每個場景的先驗（`prior.py`）

- P = 先驗的順序成功機率（只用另外 7 個場景的規律，已對母球推歪 σ 7° 平均）；sd = bootstrap 40 次的標準差（規律本身的不確定性）。
- 「可以試的範圍」= P ≥ 最高值的一半的動作佔多少（角度 × 8 個方向詞）。

| 場景 | 類型 | 先驗最高 | 角度 | caption A | 打法 | 可以試的範圍 | 排除（P < 0.05） |
|---|---|---|---|---|---|---|---|
| pool1 | 開侖 | 0.24 ± 0.04 | 242° | to the right | 擦過（b -1.44） | 14.2% | 76% |
| pool2 | 開侖 | 0.34 ± 0.06 | 54° | to the upper left | 擦過（b -1.12） | 3.0% | 81% |
| pool3 | 撞邊（bank） | 0.16 ± 0.04 | 24° | to the upper right | 瞄準（b 0.01） | 12.2% | 84% |
| pool4 | 開侖 | 0.44 ± 0.05 | 17° | toward the top of the frame | 瞄準（b 0.48） | 5.5% | 85% |
| pool5 | 開侖 | 0.40 ± 0.06 | 109° | to the upper right | 瞄準（b -0.83） | 4.8% | 84% |
| pool6b | 接力 | 0.39 ± 0.04 | 116° | to the left | 擦過（b 1.17） | 5.4% | 81% |
| pool7 | 接力 | 0.33 ± 0.05 | 133° | to the left | 瞄準（b 0.15） | 6.6% | 84% |
| pool8 | 接力 | 0.34 ± 0.05 | 324° | to the lower left | 瞄準（b 0.23） | 7.2% | 63% |

## 每個場景先驗最高的 5 個動作

### pool1（開侖；caption B = to the right）

| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |
|---|---|---|---|---|---|---|
| 242° | to the right | 擦過 | -1.44 | — | 0.24 | 0.04 |
| 200° | to the right | 擦過 | 1.53 | — | 0.24 | 0.05 |
| 208° | to the right | 瞄準 | 0.98 | 286 | 0.23 | 0.04 |
| 234° | to the right | 瞄準 | -0.88 | 172 | 0.23 | 0.04 |
| 250° | to the right | 擦過 | -1.96 | — | 0.22 | 0.04 |

### pool2（開侖；caption B = to the upper left）

| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |
|---|---|---|---|---|---|---|
| 54° | to the upper left | 擦過 | -1.12 | — | 0.34 | 0.06 |
| 28° | to the upper left | 擦過 | 1.23 | — | 0.33 | 0.06 |
| 46° | to the upper left | 瞄準 | -0.40 | 22 | 0.33 | 0.05 |
| 36° | to the upper left | 瞄準 | 0.51 | 67 | 0.32 | 0.04 |
| 62° | to the upper left | 擦過 | -1.82 | — | 0.31 | 0.06 |

### pool3（撞邊（bank）；caption B = to the lower left）

| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |
|---|---|---|---|---|---|---|
| 24° | to the upper right | 瞄準 | 0.01 | 24 | 0.16 | 0.04 |
| 24° | to the right | 瞄準 | 0.01 | 24 | 0.15 | 0.04 |
| 32° | to the upper right | 瞄準 | -0.94 | 322 | 0.15 | 0.04 |
| 16° | to the upper right | 瞄準 | 0.96 | 89 | 0.15 | 0.04 |
| 16° | to the right | 瞄準 | 0.96 | 89 | 0.15 | 0.04 |

### pool4（開侖；caption B = toward the top of the frame）

| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |
|---|---|---|---|---|---|---|
| 17° | toward the top of the frame | 瞄準 | 0.48 | 46 | 0.44 | 0.05 |
| 9° | toward the top of the frame | 擦過 | 1.32 | — | 0.42 | 0.06 |
| 25° | toward the top of the frame | 瞄準 | -0.36 | 4 | 0.41 | 0.05 |
| 20° | to the upper left | 瞄準 | 0.17 | 30 | 0.39 | 0.04 |
| 12° | to the upper left | 擦過 | 1.01 | — | 0.38 | 0.05 |

### pool5（開侖；caption B = to the upper right）

| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |
|---|---|---|---|---|---|---|
| 109° | to the upper right | 瞄準 | -0.83 | 53 | 0.40 | 0.06 |
| 101° | to the upper right | 瞄準 | 0.02 | 102 | 0.37 | 0.06 |
| 117° | to the upper right | 擦過 | -1.66 | — | 0.37 | 0.06 |
| 108° | to the right | 瞄準 | -0.72 | 62 | 0.35 | 0.06 |
| 100° | to the right | 瞄準 | 0.13 | 108 | 0.33 | 0.05 |

### pool6b（接力；caption B = to the left）

| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |
|---|---|---|---|---|---|---|
| 116° | to the left | 擦過 | 1.17 | — | 0.39 | 0.04 |
| 124° | to the left | 瞄準 | 0.52 | 155 | 0.38 | 0.03 |
| 132° | to the left | 瞄準 | -0.14 | 124 | 0.37 | 0.04 |
| 108° | to the left | 擦過 | 1.80 | — | 0.36 | 0.04 |
| 140° | to the left | 瞄準 | -0.80 | 87 | 0.35 | 0.03 |

### pool7（接力；caption B = to the left）

| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |
|---|---|---|---|---|---|---|
| 133° | to the left | 瞄準 | 0.15 | 142 | 0.33 | 0.05 |
| 132° | to the upper left | 瞄準 | 0.25 | 146 | 0.30 | 0.04 |
| 125° | to the left | 瞄準 | 0.93 | 193 | 0.30 | 0.05 |
| 141° | to the left | 瞄準 | -0.63 | 102 | 0.28 | 0.04 |
| 124° | to the upper left | 擦過 | 1.02 | — | 0.27 | 0.05 |

### pool8（接力；caption B = to the lower left）

| 角度 | caption A | 打法 | b | 物理 A 方向 | P | sd |
|---|---|---|---|---|---|---|
| 324° | to the lower left | 瞄準 | 0.23 | 338 | 0.34 | 0.05 |
| 332° | to the lower left | 瞄準 | -0.15 | 324 | 0.33 | 0.05 |
| 316° | to the lower left | 瞄準 | 0.61 | 354 | 0.33 | 0.05 |
| 340° | to the lower left | 瞄準 | -0.53 | 308 | 0.32 | 0.04 |
| 348° | to the lower left | 瞄準 | -0.89 | 285 | 0.29 | 0.05 |

熱圖：`results/prior_<場景>.png`（橫軸推的角度，縱軸 caption 的 A 方向詞，白虛線 = 瞄準 A 中心）。
