#!/bin/bash
# 從 HuggingFace 下載 Goal Force 推論需要的基礎模型，放到 inference_goal_force.py 預期的路徑
# （DiffSynth 預設從 ModelScope 下載，在台灣常常很慢）。另外下載 VACE-1.3B（修復用）。
# 用法：bash dominoRepair/scripts/download_weights.sh   （在 repo 根目錄）
# 注意：用匿名下載（token=False），避免機器上過期的 HF token 讓下載失敗。
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
GF="$REPO/goal-force"
PY="$GF/.venv-tools/bin/python"
[ -x "$PY" ] || { python3 -m venv "$GF/.venv-tools"; "$GF/.venv-tools/bin/pip" -q install huggingface_hub hf_xet; }

HF_HUB_DISABLE_IMPLICIT_TOKEN=1 "$PY" - "$GF" <<'EOF'
import sys
from huggingface_hub import snapshot_download
gf = sys.argv[1]
jobs = [
    # T5、VAE、tokenizer（inference 腳本從 Wan2.1-T2V-1.3B 的資料夾讀）
    ("Wan-AI/Wan2.1-T2V-1.3B", None),
    # VACE 1.3B：外觀修復（inpainting）用
    ("Wan-AI/Wan2.1-VACE-1.3B", None),
    # Wan2.2 I2V A14B 的 high / low noise 兩個 expert（約 115 GB）
    ("Wan-AI/Wan2.2-I2V-A14B", ["high_noise_model/*", "low_noise_model/*"]),
]
for repo, patterns in jobs:
    print("downloading", repo, flush=True)
    snapshot_download(repo, local_dir=f"{gf}/models/{repo}", allow_patterns=patterns,
                      token=False, max_workers=8)
print("weights done", flush=True)
EOF
