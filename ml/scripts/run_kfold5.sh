#!/bin/bash
# 5-fold 교차검증 — C30 조건(yolo11s-cls · 30에폭 · 224 stretch · 학습시드 42)
#
# 분할만 바꿨을 때 mAP 가 0.8470~0.9769(σ 0.0507), 클래스별로는 Undercut 0.6884~1.0000,
# Warping 0.6974~1.0000 으로 움직였다. 표본 수는 분할마다 거의 같으므로 원인은
# "어느 세션이 평가에 들어갔나"다. fold 는 모든 세션을 정확히 한 번씩 평가에 넣는다.
#
# 시험셋(41배치)은 v2_661717_s42 의 것을 그대로 물려받아 닫아둔다.
set -u
PIPE=/data/fp_output; WORK=/data/runs/stage3
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/kfold5_status.txt
: > "$STATUS"
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/kfold_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

cd "$PIPE" || exit 1
note "5-fold 시작 — GPU $(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader)"
for k in 0 1 2 3 4; do
  cfg=experiments/configs/kfold5-f$k.yaml
  step "f$k-prepare" python3 src/prepare_cls.py  --config "$cfg"
  step "f$k-train"   python3 src/train_cls.py    --config "$cfg"
  step "f$k-eval"    python3 src/evaluate_cls.py --config "$cfg"
done
note "5-fold 끝"
grep -E "^\[.*\] (OK|FAIL)" "$STATUS"
