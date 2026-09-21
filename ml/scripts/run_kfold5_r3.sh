#!/bin/bash
# R3(448²) — 해상도 곡선 상단. "더 키우면 계속 오르는가"에 답한다.
#
# 09-20 22:31 에 파드가 재생성되면서 첫 시도가 죽었다(r3-f0-prepare 직후).
# 그래서 **이미 끝난 조각은 건너뛴다.** 다시 죽어도 이어서 돌 수 있다.
#   판단 기준 — seed42/metrics.json 이 있으면 그 조각은 끝난 것이다.
set -u
PIPE=/data/fp_output; WORK=/data/runs/stage3
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/kfold_r3_status.txt
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/r3_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

cd "$PIPE" || exit 1
note "R3 시작/재개 — GPU $(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader)"
for k in 0 1 2 3 4; do
  if [ -f "/data/runs/fp_output/kfold5r3-f$k/seed42/metrics.json" ]; then
    note "SKIP  f$k (이미 끝남)"; continue
  fi
  cfg=experiments/configs/kfold5r3-f$k.yaml
  step "f$k-prepare" python3 src/prepare_cls.py  --config "$cfg"
  step "f$k-train"   python3 src/train_cls.py    --config "$cfg"
  step "f$k-eval"    python3 src/evaluate_cls.py --config "$cfg"
done
note "R3 끝"
