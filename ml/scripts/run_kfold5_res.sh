#!/bin/bash
# 해상도 곡선의 빈 칸 — R0(160²)와 R3(448²).
#
# 왜 이 둘인가
#   R1(224², 기준)과 R2(320²)는 이미 5조각으로 돌아갔다. 곡선의 양 끝이 비어 있다.
#   R0 은 "224보다 줄여도 되는가"에 답한다 — 판정 규칙 3순위가 "동률이면 작은 입력"인데
#   지금은 224 가 최소라 그 규칙이 작동할 여지가 없다.
#   R3 은 "더 키우면 계속 오르는가"에 답한다. 포화 지점을 찾아야 4단계가 끝난다.
#
#   종횡비 축은 R2 짝(320² stretch 대 480x224 native)에서 차이가 사실상 0 으로 나왔다.
#   그래서 전부 stretch 로 둔다. 이 둘은 어느 설계로 가든 필요한 조건이다.
#
# R0 을 먼저 돌린다 — 싸고(조각당 ~30분) 곡선 하단을 빨리 채운다.
# R3 은 픽셀이 4배라 조각당 90~110분으로 예상한다.
set -u
PIPE=/data/fp_output; WORK=/data/runs/stage3
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/kfold_res_status.txt
: > "$STATUS"
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/res_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

note "앞 큐 종료 대기"
while pgrep -f "run_kfold5_r2.sh" > /dev/null; do sleep 60; done
note "해상도 곡선 시작 — GPU $(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader)"

cd "$PIPE" || exit 1
for tag in r0 r3; do
  for k in 0 1 2 3 4; do
    cfg=experiments/configs/kfold5$tag-f$k.yaml
    step "$tag-f$k-prepare" python3 src/prepare_cls.py  --config "$cfg"
    step "$tag-f$k-train"   python3 src/train_cls.py    --config "$cfg"
    step "$tag-f$k-eval"    python3 src/evaluate_cls.py --config "$cfg"
  done
  note "$tag 5조각 완료"
done
note "해상도 곡선 끝"
