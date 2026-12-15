#!/bin/bash
# Wan2.2 / Wan2.1 權重從 Hugging Face 下載到 goal-force/models/；快取都在 goal-force/.cache/，不寫到其他地方。
set -u
cd "$(dirname "$0")/../goal-force"
export HF_HOME=$PWD/.cache/hf XDG_CACHE_HOME=$PWD/.cache TMPDIR=$PWD/.cache/tmp HF_HUB_DOWNLOAD_TIMEOUT=60
mkdir -p "$TMPDIR"
for i in 1 2 3 4 5; do
  echo "[$(date '+%F %T')] attempt $i"
  venv/bin/python -c "
from huggingface_hub import snapshot_download
snapshot_download('Wan-AI/Wan2.2-I2V-A14B', local_dir='models/Wan-AI/Wan2.2-I2V-A14B', max_workers=8,
                  allow_patterns=['high_noise_model/*', 'low_noise_model/*'])
snapshot_download('Wan-AI/Wan2.1-T2V-1.3B', local_dir='models/Wan-AI/Wan2.1-T2V-1.3B', max_workers=8,
                  allow_patterns=['google/*', 'models_t5_umt5-xxl-enc-bf16.pth', 'Wan2.1_VAE.pth'])
print('ok')
" && { echo "[$(date '+%F %T')] DONE"; du -sh models; exit 0; }
  sleep 30
done
echo "[$(date '+%F %T')] FAILED"
