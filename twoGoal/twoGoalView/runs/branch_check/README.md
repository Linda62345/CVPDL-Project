# ViewForce 其他 branch 有沒有我們 8 張照片的標註（2026-12-14）

- branch：`main`（12/14 新增 `remote_render/refined`）、`review/fullframe-ball-material`、`review/orbit-dual-view-eight`。
- **有**：scene_01–08 就是我們的 8 張撞球照片（看 `orbit_overview.jpg`、`refined_scene01.jpg`；對應關係是看圖判斷，待確認）：
  scene_01 = pool8、02 = pool7、03 = pool6b、04 = pool5、05 = pool4、06 = pool3、07 = pool1、08 = pool2。
- 有的資料（`review/orbit-dual-view-eight` 的 `outputs/viewforce/orbit_dual_view_2026-12-07/models/`）：
  - `scene_XX.glb`：桌子、桌框、球、球桿、背景的 3D 模型（glTF，Y 軸向上）。
  - `scene_XX.json`：桌面中心與大小（span）、原照片相機位置（source_eye）、每顆球的半徑、球心軌跡（81 幀，15 fps；第 0 幀 = 照片上的位置）。
  - 方法：VGGT 單圖估相機和深度 + 手標球心、半徑和可見桌面校正。
- **沒有的**：完整的原照片相機（焦距、旋轉 K、R）和 world.json。這些在他們本機的 runtime 資料夾（`scene06_standard_ZNJvaH/...` 等），沒有上傳。
- 注意：他們的球路是他們自己設計的單球短位移（0.15–0.43 m），不是我們的 C → A → B。模型尺度是估計值（球半徑約 0.07，不是真實的 0.03 m）。
