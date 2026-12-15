# ViewForce photo_to_billiards 試跑我們的 8 張照片（2026-12-14，CPU）

- 程式：`../../ViewForce/viewforce/research/photo_to_billiards.py`（未修改），用 goal-force 的 venv 執行。
- 照片：`twoGoal/data/photos/` 的原始照片（未裁切）。
- 兩種模式：`<場景>_auto`（全自動偵測球）、`<場景>_ourballs`（給 01_baseline 人工標的 C、A、B 位置）。
- 總覽圖：`contact_sheet.jpg`（ourballs 模式的 detection.jpg；綠框 = 估出的桌面四邊形）。

| 場景 | 桌面四邊形 | 相機殘差 (px) | 判斷 |
|---|---|---|---|
| pool1 | 斜切過桌面，沒對到遠端桌邊 | 62 | 失敗 |
| pool2 | 偵測不到桌布 | — | 失敗 |
| pool3 | 大致對到藍色桌面 | 8.5 | 可用（要人工微調角點） |
| pool4 | 近拍，桌邊不在畫面內，四邊形 ≈ 畫面邊框 | 4.5 | 幾何不可靠 |
| pool5 | 桌子超出畫面，四邊形斜切 | 3.4 | 幾何不可靠 |
| pool6b | 近拍，四邊形 = 畫面邊框 | 7.0 | 幾何不可靠 |
| pool7 | 大致框住，但右側桌子超出畫面 | 30 | 不可靠 |
| pool8 | 近拍，四邊形 ≈ 畫面下半部邊框 | 6.7 | 幾何不可靠 |

自動偵測球：只有 pool3（3 顆）、pool5（4 顆，多 1 顆）大致對；pool4 物件太多失敗，pool6b、pool7、pool8 偵測到 10–18 顆（照片裡本來就有很多球）。
