#!/bin/bash
# 모델 전수조사 — v8/11/26 × n/s/m/l/x · 480 고정 · 에폭 30 · 시드 7 (2026-10-23, 스크리닝 1차)
# 11s 는 s480_e30_seed7 (기존 run) 재사용. 결과는 sweep_results.csv (diag 4규칙).
set -u
DATA=/data/data/bbox_v3
RUNS=/data/runs/bbox_v3
CODE=/data/fp_output/field_bbox
WTS=/data/data/weights_sweep
STATUS=$RUNS/status.txt

for M in yolov8n yolov8s yolov8m yolov8l yolov8x yolo11n yolo11m yolo11l yolo11x yolo26n yolo26s yolo26m yolo26l yolo26x; do
  NAME=${M}_e30_seed7
  echo "$(date '+%F %T') start $NAME" >> "$STATUS"
  yolo detect train model=$WTS/$M.pt data=$DATA/dataset.yaml imgsz=480 epochs=30 batch=16 \
    seed=7 patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True \
    || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; continue; }
  for SP in val val2nd; do
    python3 $CODE/diag_selection.py --weights $RUNS/$NAME/weights/last.pt --data-dir $DATA \
      --split $SP --imgsz 480 --name ${NAME}_${SP} --out $RUNS/sweep_results.csv \
      >> "$RUNS/diag_${NAME}_$SP.log" 2>&1 \
      || echo "$(date '+%F %T') FAIL diag $NAME $SP" >> "$STATUS"
  done
  echo "$(date '+%F %T') done $NAME" >> "$STATUS"
done
echo "$(date '+%F %T') SWEEP_DONE" >> "$STATUS"
