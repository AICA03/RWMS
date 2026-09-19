#!/bin/bash
# 다중박스 통제 실험 — 같은 238장·같은 5조각에서 라벨 형식만 바꿔 비교한다.
#   multi  : 1차 박싱 그대로 (결함마다 박스, 335개)
#   single : 같은 이미지의 박스들을 감싼 외접 박스 하나 (238개) — v9 기준을 흉내낸 대조군
# 차이는 라벨 형식 하나뿐이다.
#
# 묻는 것: "결함마다 박스를 치면 위치를 구분할 수 있는가"
# 데이터가 작으므로(238장·9클래스) 절대값이 아니라 두 조건의 차이만 읽는다.
set -u
ROOT=/data/work/stage3; WORK=/data/runs/stage3; BOX=/data/data/stage3/multibox
STATUS=$WORK/multibox_status.txt
: > "$STATUS"
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/mb_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

note "다중박스 통제 실험 시작 — 238장 · 5조각"
for V in multi single; do
  step "train-$V" python3 "$ROOT/src/train_det.py" --mode box \
    --boxing-root "$BOX" --work "$WORK" --weights-dir /data/work/weights \
    --label-dir "labels_$V" --name "mb-$V" \
    --epochs 250 --imgsz 640 --batch 8 --patience 40 --workers 4
  step "score-$V" python3 "$ROOT/src/score_axis3.py" --predictions "$WORK/predictions" \
    --boxing-root "$BOX" --mode "mb-$V" --label-dir "labels_$V" --out "$WORK/scores/axis3_mb-$V.json"
done
note "다중박스 실험 끝"
grep -E "^\[.*\] (OK|FAIL)" "$STATUS"
