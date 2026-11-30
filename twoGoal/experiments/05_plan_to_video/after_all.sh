#!/bin/bash
# B2 跑完後自動做縮圖（只用 CPU）
HERE=$(cd "$(dirname "$0")" && pwd)
until grep -qa "^DONE tag=B2" "$HERE/logs/run_B2.log" 2>/dev/null; do sleep 120; done
"$HERE/../../../goal-force/venv/bin/python" "$HERE/make_sheets_all.py" >> "$HERE/logs/sheets.log" 2>&1
echo "[$(date '+%F %T')] sheets done" >> "$HERE/logs/queue.log"
