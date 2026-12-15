#!/bin/bash
# goal 批次跑完後：(1) 權重搬到家目錄（本機硬碟）並用 symlink 接回 (2) 開跑 order 批次
# 網路磁碟上的原檔只改名成 *_nfs_backup，不刪除。
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
GF=$(cd "$HERE/../../../goal-force" && pwd)
LOG=$HERE/logs/after_goal.log
DST=$HOME/gf_weights
log(){ echo "[$(date '+%F %T')] $*" >> "$LOG"; }

log "waiting for goal batch to finish"
until grep -qa "^DONE caption=goal" "$HERE/logs/run_goal.log" 2>/dev/null && ! pgrep -f inference_goal_force >/dev/null; do sleep 60; done
log "goal batch finished: $(grep -a '^DONE caption=goal' "$HERE/logs/run_goal.log" | tail -1)"

# ---- (1) 複製權重到家目錄
mkdir -p "$DST/checkpoints/goal_force"
log "copying models/ -> $DST/models"
rsync -a "$GF/models/" "$DST/models/" >> "$LOG" 2>&1 || { log "rsync models FAILED, keep NFS weights"; SKIP_SWAP=1; }
rsync -a "$GF/checkpoints/goal_force/step-3000.safetensors" "$DST/checkpoints/goal_force/" >> "$LOG" 2>&1 || { log "rsync ckpt FAILED"; SKIP_SWAP=1; }

if [ -z "${SKIP_SWAP:-}" ]; then
  src_n=$(find "$GF/models" -type f | wc -l); dst_n=$(find "$DST/models" -type f | wc -l)
  src_b=$(du -sb "$GF/models" | cut -f1);     dst_b=$(du -sb "$DST/models" | cut -f1)
  ck_s=$(stat -c %s "$GF/checkpoints/goal_force/step-3000.safetensors"); ck_d=$(stat -c %s "$DST/checkpoints/goal_force/step-3000.safetensors")
  log "verify models files $src_n/$dst_n bytes $src_b/$dst_b ; ckpt $ck_s/$ck_d"
  if [ "$src_n" = "$dst_n" ] && [ "$src_b" = "$dst_b" ] && [ "$ck_s" = "$ck_d" ]; then
    cd "$GF"
    mv models models_nfs_backup && ln -s "$DST/models" models
    mv checkpoints/goal_force/step-3000.safetensors checkpoints/goal_force/step-3000.safetensors.nfs_backup \
      && ln -s "$DST/checkpoints/goal_force/step-3000.safetensors" checkpoints/goal_force/step-3000.safetensors
    log "swapped to local weights: $(readlink models), $(readlink checkpoints/goal_force/step-3000.safetensors)"
  else
    log "verification mismatch, keep NFS weights (no swap)"
  fi
fi

# ---- (2) 開跑 order 批次
log "starting order batch"
bash "$HERE/run_baseline.sh" order
log "order batch finished: $(grep -a '^DONE caption=order' "$HERE/logs/run_order.log" | tail -1)"
