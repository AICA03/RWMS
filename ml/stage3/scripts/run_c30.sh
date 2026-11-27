#!/bin/bash
# C(분류 기본형) 30에폭 — D30 재실험이 끝난 뒤에 돈다.
# 처음 시도에서 WELD_DATA_ROOT 가 없어 실패했다. 우리 파이프라인 config 가 이 변수를 치환한다.
set -u
ROOT=/data/work/stage3; PIPE=/data/fp_output; WORK=/data/runs/stage3
DATA=/data/intel_weld_full/raid/intel_robotic_welding_dataset
export WELD_DATA_ROOT=$DATA
INDEX=$ROOT/data/boxing_index.json; IMGS=/data/data/stage3/weld_1cls_v9/images/train
STATUS=$WORK/rerun30_status.txt
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/rerun_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

note "C30 대기 — D30 재실험 종료를 기다린다"
while pgrep -f "run_rerun30.sh" > /dev/null; do sleep 60; done
note "C30 시작"

cp "$ROOT/configs/exp-s3c30.yaml" "$PIPE/experiments/configs/exp-s3c30.yaml"
cd "$PIPE" || exit 1
step C30-train python3 src/train_cls.py --config experiments/configs/exp-s3c30.yaml
step C30-eval  python3 src/evaluate_cls.py --config experiments/configs/exp-s3c30.yaml

cd "$ROOT" || exit 1
for s in 42 1337 2026 7 123; do
  w=/data/runs/fp_output/exp-s3c30/seed$s/weights/best.pt
  [ -f "$w" ] || { note "SKIP  dump C30-seed$s"; continue; }
  python3 src/dump_cls_preds.py --kind ultralytics --weights "$w" --index "$INDEX" \
    --image-root "$IMGS" --tag "C30-seed$s" --out "$WORK/preds_cls/C30-seed$s.json" \
    >> "$WORK/rerun_dump.log" 2>&1 && note "OK    dump C30-seed$s" || note "FAIL  dump C30-seed$s"
done

step score-axis1-30 python3 src/score_axis1.py --index "$INDEX" \
  --det "A-detect:$WORK/predictions:box" --det "B-seg:$WORK/predictions:seg" \
  --cls "C10-base:$WORK/preds_cls/C-seed*.json" \
  --cls "D10-head:$WORK/preds_cls/D-seed*.json" \
  --cls "C30-base:$WORK/preds_cls/C30-seed*.json" \
  --cls "D30-head:$WORK/preds_cls/D30-seed*.json" \
  --out "$WORK/scores/axis1_30ep.json"
note "C30 끝 — 30에폭 재실험 완료"
