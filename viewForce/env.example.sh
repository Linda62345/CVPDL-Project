# Copy to env.sh, edit the paths, then `source env.sh`. No credentials belong here.
export PYTHON=python                                   # interpreter with requirements.txt + goal-force installed
export GOAL_FORCE_DIR=$PWD/../goal-force                 # created by ../setup/install.sh; also provides diffsynth and models/Wan-AI
export SAM3_PATH=/path/to/sam3                         # local snapshot of facebook/sam3 (gated model on Hugging Face)
export VGGT_REPO=/path/to/vggt                         # clone of facebookresearch/vggt
export VGGT_WEIGHTS=/path/to/VGGT-1B/model.pt
export LAMA_PATH=/path/to/big-lama.pt                  # TorchScript LaMa checkpoint
