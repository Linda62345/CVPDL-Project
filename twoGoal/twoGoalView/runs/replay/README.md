# twoGoal 影片 → ViewForce 3D 全視角重播（v2，2026-12-15，CPU）

- `build_replay.py`：實驗 17 的 5 支影片（g1_pool1、g2_pool2、g1_pool8、g2_pool8 成功；g1_pool4 幾乎成功）
  → 08 驗證器追蹤 C、A、B → 影片座標換回原照片（crop_box）→ 用 `../vf_scenes/camera_fit.json` 的相機投影到桌面（球心高度 = 半徑）→ 5 幀平滑。
- `viewer/`：改自 ViewForce `orbit_dual_view_2026-12-07` 的檢視器（three.js，vendor 已附）。
  - 選單切換 5 支影片；「播放球路」同時播放 3D 重播和右下角原本的 Goal Force 影片（同步）。
  - 「原照方位」= 反推的原照片相機；可拖曳旋轉、滾輪縮放、自動環繞。
  - 開啟：在 `viewer/` 執行 `python3 -m http.server 8876 --bind 127.0.0.1`，瀏覽器開 http://127.0.0.1:8876/ 。
- `check/`：追蹤檢查影片 `<id>_track.mp4`、抽幀 `track_sheet.jpg`、俯視球路 `topview.jpg`。

## 多視角影片（v2，給使用者檢查用，不需要瀏覽器）
- `render_multiview.py` → `multiview/<id>_multiview.mp4`（H.264，1664×960，15 fps，5.4 秒）。
  - 左上：原本的 Goal Force 影片；右上：3D 重播，原照片相機、和影片同一個裁切（可以逐點對照）；
  - 左下：俯視（桌子長邊水平，照片相機那一側在下方）＋球路；右下：繞桌子轉 90° 的側面＋球路。
  - 桌布、球的顏色從原照片取樣；桌框、球的明暗、陰影是簡單模型。
- `multiview/overview_frame040.jpg`：5 支影片第 40 幀的總覽。
- v2 修正：球出畫面後（g1_pool1 的 A 第 53 幀、g1_pool8 的 B 第 52 幀、g2_pool8 的 B 第 66 幀）不再用追蹤，改用出畫面那一刻的速度，照 ViewForce 的阻力（v·e^(−0.55t)）在桌面上滑停、碰桌邊反彈 0.9。
- 使用者看過追蹤檢查影片：追蹤得滿好。

## 已知問題（v1，部分已在 v2 修正）
- 追蹤：球離開影片畫面後追蹤會卡住或亂跳（g1_pool1 的 A、g2_pool8 的 B）；g1_pool1 的 C 在第 15–25 幀跳到別處。
- 遠端（離相機遠）的球，像素誤差換到桌面會放大：g1_pool4 的 C、B 跑到模型桌面外。
- 模型桌面大小（span）是 ViewForce 估的，可能比真實桌子小。
- 這台伺服器沒有瀏覽器，3D 頁面還沒實際開過測試。

## 3D 環繞影片（2026-12-15，CPU）
- `render_orbit.py` → `orbit/`（H.264，1280×720，15 fps），每支 twoGoal 影片兩種：
  - `<id>_orbit_play.mp4`：鏡頭一邊繞桌子一圈、一邊播放球路（球路放慢 3 倍，約 16 秒）。
  - `<id>_orbit_then_play.mp4`：球不動、鏡頭繞一圈（12 秒）→ 回到原照片方向，放慢 2 倍播放球路（約 11 秒），共約 23 秒。
- 鏡頭從原照片相機的方向出發（同方位角、仰角，拉遠看整張桌子），整圈焦距固定。右下角小視窗是原 Goal Force 影片，和球路同步。

## 用 ViewForce 的 3D 模型輸出（2026-12-15，CPU）
- `render_glb.py` → `glb/`：無頭 Chromium（Playwright，SwiftShader 軟體 WebGL，裝在 `twoGoal/twoGoalView/.venv`、`twoGoal/twoGoalView/.cache/ms-playwright`）跑 `viewer/`，逐幀截圖。畫面是 ViewForce 的 `scene_XX.glb`（木紋桌框、桌腳、球桿、背景牆、照片取樣材質）。
- 每支 5 種影片 × 3：`<id>_orbit_play.mp4`、`<id>_orbit_then_play.mp4`、`<id>_multiview.mp4`；相機、球路和 `orbit/`、`multiview/` 完全相同。
- 執行前要在 `viewer/` 開 `python3 -m http.server 8876 --bind 127.0.0.1`；每張截圖約 0.4 秒，5 支共約 30 分鐘。
- 已知：ViewForce 模型的桌子範圍和照片不完全一樣（例如 pool1 的 B 在模型裡幾乎貼桌框）；模型裡的球桿是靜止的。

## 忠實版 / 修正版（2026-12-16，CPU）
- 使用者回報：g1_pool1、g2_pool2、g1_pool4 的 A 偷跑，g1_pool8、g2_pool2 的 B 偷跑，g1_pool4 的球掉出桌外，g1_pool1 母球軌跡怪。
- 原因不是 2D 追蹤器：原照片多半很斜，畫面上看起來重疊的兩顆球，在 3D 裡可能前後隔好幾顆球；Goal Force 只要畫面上碰到就讓被撞球動。斜角下遠處 1 個像素 = 好幾公分，所以 pool4 的球會被深度誤差推出桌外。5 幀平均也會讓球提早 1–2 幀動。
- `make_versions.py` 從同一份追蹤做兩版（`viewer/models/<id>_raw.json`、`<id>_fixed.json`），檢查數字在 `versions_check.json`，俯視比對圖 `check/versions_topview.jpg`（`plot_versions.py`）：
  - **raw（忠實版）**：保留 Goal Force 的時間點；被撞球開始動那一刻若兩球表面還差 > 0.5 個半徑，記成假碰撞。
  - **fixed（修正版）**：5 幀中位數去抖動 → 開始動之前固定在起點、只平滑之後那段 → 碰撞對齊（被撞球開始動那一幀，撞球移到接觸位置；接觸法線與被撞球出發方向差 ±60° 內、取移動最少的；前 12 幀 / 後 15 幀過渡）→ 出畫面外插 → 推開重疊的球 → 超出桌面就對桌邊鏡射。
- 被撞球開始動時的表面間距（球半徑；≤0.5 視為有碰到）：

| 影片 | 事件 | 間距 |
|---|---|---|
| g1_pool1 | C→A 第 20 幀 | 7.2（假） |
| g1_pool1 | C→B 第 57 幀 | 0.8（假） |
| g2_pool2 | C→A 第 16 幀 | 2.3（假） |
| g2_pool2 | C→B 第 40 幀 | 2.2（假） |
| g1_pool8 | C→B 第 52 幀 | 1.4（假） |
| g2_pool8 | C→A 第 51 幀 | 0.5 |
| g2_pool8 | C→B 第 66 幀 | 0.2 |
| g1_pool4 | C→A 第 21 幀 | −0.5（重疊） |
| g1_pool4 | C→B 第 37 幀 | 6.8（假） |

- 修正版：掉出桌外 0、球重疊 0；投影回原影片和追蹤點差的中位數 0–13 像素，碰撞前後最多約 100 像素（修正就是在那裡）。
- 影片：`glb_raw/`（橘色標籤，假碰撞用洋紅色圈出兩球當時位置和間距）、`glb_fixed/`（綠色標籤），各 5 支 × 3 種。`render_glb.py` 用 `GLB_OUT` 指定輸出資料夾。
