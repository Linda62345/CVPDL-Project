# 方法 2：用 ViewForce 的 3D 模型反推原照片相機（2026-12-14，CPU）

- 模型：ViewForce `review/orbit-dual-view-eight` 的 `models/scene_XX.json`、`.glb`（用 git show 取出，未改動他們的 repo）。
- 對應：pool8 = scene_01、pool7 = 02、pool6b = 03、pool5 = 04、pool4 = 05、pool3 = 06、pool1 = 07、pool2 = 08。
- `fit_camera.py`：相機位置用他們的 source_eye，旋轉和焦距用「模型球心 3D ↔ 我們 01 人工標的 C、A、B 像素（含球的半徑）」以最小平方法求；球多的場景試所有 C、A、B 對應，選讓其他球也投影到照片上真的有球的那組。
  - pool1：ViewForce 為了展示把黃球（我們的 C）往桌內移了，所以依顏色固定對應（黃 = C、紅 = A、白 = B），黃球的桌面位置一起求（移回約 0.15 m）。
- 輸出：`camera_fit.json`（每個場景的 K、R、相機位置、C/A/B 對應的模型球、和照片一致的 C/A/B 3D 位置 CAB_world）、`overlay_<場景>.jpg`、`overlay_all.jpg`（青色 = 模型桌面外框和格線、紅圈 = C/A/B、白圈 = 其他球、綠十字 = 我們標的位置）。

| 場景 | C、A、B 重投影誤差 (px) | 其他球離照片上的球 (px) |
|---|---|---|
| pool1 | 7.0 | — |
| pool2 | 2.8 | 8.5 |
| pool3 | 1.5 | — |
| pool4 | 2.1 | 9.9 |
| pool5 | 0.8 | — |
| pool6b | 1.0 | 9.7 |
| pool7 | 0.2 | 8.4 |
| pool8 | 1.4 | — |

注意：每個場景的模型尺度不同（球半徑 0.024–0.069 模型單位），之後換算物理時用球半徑正規化。
