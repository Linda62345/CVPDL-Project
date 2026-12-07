# 期末簡報備份（2026-12-07）

正本是 claude.ai 上的 Slides artifact（只有擁有者能開）：https://claude.ai/artifact/5zBq5X95EMEoTA4MbeSYd1
這裡是同一版的檔案備份，在網頁上改過之後要重新備份。

- `deck.json`：投影片順序（`order`）和章節。
- `deck.css`：共用樣式。
- `slides/*.html`：每頁一個檔案；`<aside>` 裡是講稿（含每頁大約幾秒、什麼時候播影片）。
- `merge_frames.jpg`：`twodots.html` 用的圖（02 pool8 合併後的控制訊號，第 0、40、80 幀）。網頁版用的是上傳的副本，所以 html 裡的 `/_blob/...` 路徑在這裡打不開。

簡報要播的影片：`experiments/compilation/success_grid_pool{8,4,2,7}.mp4`（`make_grid.py` 產生）。
