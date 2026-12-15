# twoGoalView：twoGoal 影片的 3D 全視角重播

把 twoGoal（實驗 17，Goal Force 生成）的撞球影片，追蹤三顆球（C、A、B）後，投影到 ViewForce 從原照片重建的 3D 場景，從任何角度重播。全部只用 CPU。

流程：Goal Force 生成影片 → 追蹤三顆球（twoGoal 08 驗證器）→ 用反推的相機換到 3D 桌面 → ViewForce 的 3D 模型 + 無頭瀏覽器逐幀輸出 mp4。

| 資料夾 | 內容 |
|---|---|
| `runs/photo_parse_v1/` | 試 ViewForce 的照片解析（多數照片看不到桌角，只有 pool3 可用） |
| `runs/branch_check/` | ViewForce 其他 branch 的檢查：`review/orbit-dual-view-eight` 有我們 8 張照片的 3D 模型 |
| `runs/vf_scenes/` | 從 ViewForce 模型反推原照片相機（`fit_camera.py` → `camera_fit.json`） |
| `runs/replay/` | 追蹤 → 3D 重播 → 輸出影片；**成果影片在 `glb_fixed/`（修正版）和 `glb_raw/`（忠實版）**，說明見該資料夾的 README |

## 來源：ViewForce（從哪裡 clone、用了哪些檔案）
- **repo**：<https://github.com/XintiWu/ViewForce>（同學 XintiWu 的專案），clone 到 `twoGoal/twoGoalView/ViewForce/`：
  ```
  git clone https://github.com/XintiWu/ViewForce.git twoGoal/twoGoalView/ViewForce
  ```
  我們用的版本：`main` 在 `3e8cb33`（2026-12-11）；3D 模型取自 branch `review/orbit-dual-view-eight` 的 `241771f`（2026-12-07）。
- **用到的檔案**（都在 branch `review/orbit-dual-view-eight` 的 `outputs/viewforce/orbit_dual_view_2026-12-07/` 底下）：

| ViewForce 的檔案 | 內容 | 我們怎麼用 | 有沒有推到這個 repo |
|---|---|---|---|
| `models/scene_01.glb` … `scene_08.glb` | 我們 8 張撞球照片的 3D 模型（VGGT 估相機和桌面＋人工標球，桌框、桌腳、球桿、背景牆，照片取樣材質） | 輸出影片時的畫面 | ❌ 沒推（照片權利限私人研究交接） |
| `models/scene_01.json` … `scene_08.json` | 桌面中心和大小、每顆球的 3D 位置和半徑、原照片相機位置 | 反推相機、球的起點、不動的其他球 | ✅ `runs/vf_scenes/` |
| `viewer.js`、`index.html` | three.js 的 3D 檢視器 | 改成可以播放我們的球路、讓無頭瀏覽器逐幀截圖 | ✅ 改過的版本在 `runs/replay/viewer/` |
| `vendor/` | three.js 函式庫（MIT，見 `vendor/LICENSE`） | 檢視器用 | ✅ `runs/replay/viewer/vendor/` |

- 場景對應：pool8 = scene_01、pool7 = 02、pool6b = 03、pool5 = 04、pool4 = 05、pool3 = 06、pool1 = 07、pool2 = 08。
- 不是 ViewForce 的、我們自己做的：照片相機的焦距和朝向（`runs/vf_scenes/fit_camera.py`）、pool1 黃球移回照片上的位置、Goal Force 影片的追蹤和換到 3D、修正版／忠實版、所有輸出影片。**球怎麼動來自 Goal Force 影片，不是 ViewForce 的物理**（只有球滾出影片畫面後，用 ViewForce 的阻力和碰邊反彈公式補完）。

## 要重跑需要的東西（不在 git 裡）
- ViewForce：照上面 clone。
- 3D 模型：從 branch 取出，放到 `runs/vf_scenes/`：
  ```
  cd twoGoal/twoGoalView/ViewForce && git fetch origin review/orbit-dual-view-eight
  for i in 1 2 3 4 5 6 7 8; do
    git show origin/review/orbit-dual-view-eight:outputs/viewforce/orbit_dual_view_2026-12-07/models/scene_0$i.glb > ../runs/vf_scenes/scene_0$i.glb
  done
  ```
  `runs/replay/build_replay.py` 會再把它複製成 `viewer/models/<id>.glb`。
- 環境：`python3 -m venv .venv && .venv/bin/pip install playwright numpy pillow opencv-python-headless "imageio[ffmpeg]"`，
  `PLAYWRIGHT_BROWSERS_PATH=$PWD/.cache/ms-playwright .venv/bin/python -m playwright install chromium-headless-shell`。
  追蹤和相機反推用 goal-force 的 venv（見 `setup/`）。
