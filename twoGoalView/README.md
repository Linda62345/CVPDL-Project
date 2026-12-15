# twoGoalView：twoGoal 影片的 3D 全視角重播

把 twoGoal（實驗 17，Goal Force 生成）的撞球影片，追蹤三顆球（C、A、B）後，投影到 ViewForce 從原照片重建的 3D 場景，從任何角度重播。全部只用 CPU。

流程：Goal Force 生成影片 → 追蹤三顆球（twoGoal 08 驗證器）→ 用反推的相機換到 3D 桌面 → ViewForce 的 3D 模型 + 無頭瀏覽器逐幀輸出 mp4。

| 資料夾 | 內容 |
|---|---|
| `runs/photo_parse_v1/` | 試 ViewForce 的照片解析（多數照片看不到桌角，只有 pool3 可用） |
| `runs/branch_check/` | ViewForce 其他 branch 的檢查：`review/orbit-dual-view-eight` 有我們 8 張照片的 3D 模型 |
| `runs/vf_scenes/` | 從 ViewForce 模型反推原照片相機（`fit_camera.py` → `camera_fit.json`） |
| `runs/replay/` | 追蹤 → 3D 重播 → 輸出影片；**成果影片在 `glb_fixed/`（修正版）和 `glb_raw/`（忠實版）**，說明見該資料夾的 README |

## 要重跑需要的東西（不在 git 裡）
- ViewForce：`git clone https://github.com/XintiWu/ViewForce.git twoGoalView/ViewForce`。
- 3D 模型：從 ViewForce 的 branch 取出，放到 `runs/vf_scenes/`：
  `git -C ViewForce show origin/review/orbit-dual-view-eight:<路徑>/scene_0N.glb > runs/vf_scenes/scene_0N.glb`（路徑見 `runs/branch_check/README.md`）。
  `runs/replay/build_replay.py` 會再把它複製成 `viewer/models/<id>.glb`。
- 環境：`python3 -m venv .venv && .venv/bin/pip install playwright numpy pillow opencv-python-headless "imageio[ffmpeg]"`，
  `PLAYWRIGHT_BROWSERS_PATH=$PWD/.cache/ms-playwright .venv/bin/python -m playwright install chromium-headless-shell`。
  追蹤和相機反推用 goal-force 的 venv（見 `setup/`）。
