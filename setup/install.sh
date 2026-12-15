#!/bin/bash
# 安裝共用環境：在 repo 根目錄執行  bash setup/install.sh
# 結果：CVPDL-Project/goal-force/（原版程式固定在 GF_COMMIT + 套用 goal-force.patch）和 goal-force/venv/
# 測試環境：RTX 5090、CUDA 12.8、Python 3.12、torch 2.8.0+cu128
set -euo pipefail
GF_COMMIT=2d0209dc27333bffdb3f06df657ae05b11407615
REPO=$(cd "$(dirname "$0")/.." && pwd)
cd "$REPO"

# 1. 原版 goal-force，固定版本，再套上我們的修改
if [ ! -d goal-force ]; then
  git clone https://github.com/brown-palm/goal-force.git goal-force
fi
cd goal-force
git checkout "$GF_COMMIT"
if git apply --check "$REPO/setup/goal-force.patch" 2>/dev/null; then
  git apply "$REPO/setup/goal-force.patch"; echo "patch applied"
else
  echo "patch 已套用過或衝突，請手動檢查：git status"
fi

# 2. venv（5090 需要 cu128 版的 torch；舊卡可以改用原版 README 的 cu121）
if [ ! -d venv ]; then
  python3 -m venv venv
  venv/bin/pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu128
  venv/bin/pip install -e .
fi
venv/bin/python -c "import torch, diffsynth; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"

# 3. 權重（約 130 GB）
#    同一台機器上已經有人下載過時，設 GF_WEIGHTS 用 symbolic link 共用，不要重複下載：
#      GF_WEIGHTS=/service/flux/linda623458/gf_weights bash setup/install.sh
#    GF_WEIGHTS 底下要有 models/Wan-AI/... 和 checkpoints/goal_force/step-3000.safetensors
if [ -n "${GF_WEIGHTS:-}" ]; then
  ln -sfn "$GF_WEIGHTS/models" models
  mkdir -p checkpoints/goal_force
  ln -sfn "$GF_WEIGHTS/checkpoints/goal_force/step-3000.safetensors" checkpoints/goal_force/step-3000.safetensors
  ls -L models/Wan-AI checkpoints/goal_force/step-3000.safetensors >/dev/null && echo "weights linked from $GF_WEIGHTS"
else
  #  Goal Force checkpoint → goal-force/checkpoints/
  venv/bin/python scripts/download_files/download_checkpoints.py
  #  Wan2.2-I2V-A14B 基礎模型 → goal-force/models/（第一次跑 demo 時自動下載）
  echo "最後一步請手動執行，會下載 Wan2.2 並產生測試影片："
  echo "  cd goal-force && VRAM_LIMIT_GB=16 venv/bin/python scripts/inference/inference-Wan2.2-I2V-A14B-base-model-demo.py"
fi
