#!/bin/bash
# R2 짝 — 비슷한 픽셀 예산에서 왜곡 유무만 다른 두 조건.
#
# 왜 이 두 개인가
#   R1 native(352x160)는 왜곡을 없애는 대신 수직 해상도를 224 -> 160 으로 낮춘다.
#   두 가지가 동시에 바뀌어 교란이다(조각 0에서 변형 AP 0.7022 -> 0.6255 로 나빠졌다).
#
#   native 의 이득은 곧 "가로를 덜 압축한다"이고 그건 수평 픽셀을 늘리는 것이라,
#   왜곡 제거와 픽셀 증가는 원리상 분리되지 않는다. 그래서 대조군을 세운다 —
#     R2 stretch 320x320 (2.04배 픽셀 · 왜곡 유지)
#     R2 native  480x224 (2.14배 픽셀 · 왜곡 없음 · 수직은 기준과 같은 224)
#   비슷한 예산에서 둘을 비교하면 왜곡 제거분만 남는다.
#
# 앞 큐가 끝난 뒤에 시작한다. 기준선은 이미 돌아간 kfold5-f* 이고 같은 5조각을 쓴다.
set -u
PIPE=/data/fp_output; WORK=/data/runs/stage3
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/kfold_r2_status.txt
: > "$STATUS"
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/r2_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

note "앞 큐 종료 대기"
while pgrep -f "run_kfold5_pairs.sh" > /dev/null; do sleep 60; done
note "R2 짝 시작 — GPU $(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader)"

cd "$PIPE" || exit 1
for tag in r2s nat2; do
  for k in 0 1 2 3 4; do
    cfg=experiments/configs/kfold5$tag-f$k.yaml
    step "$tag-f$k-prepare" python3 src/prepare_cls.py  --config "$cfg"
    step "$tag-f$k-train"   python3 src/train_cls.py    --config "$cfg"
    step "$tag-f$k-eval"    python3 src/evaluate_cls.py --config "$cfg"
  done
  note "$tag 5조각 완료"
done
note "R2 짝 끝"
