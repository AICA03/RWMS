#!/bin/bash
# yolo11m 시드 확정 측정 — 480 · 에폭 30 · 시드 42/1337/2026/123 (seed7 은 전수조사 run 재사용)
# 비교 대상: 11s 5시드(rules.csv) vs 11m 5시드. 결과는 sweep_results.csv 에 누적.
set -u
DATA=/data/data/bbox_v3
RUNS=/data/runs/bbox_v3
CODE=/data/fp_output/field_bbox
WTS=/data/data/weights_sweep
STATUS=$RUNS/status.txt
for SEED in 42 1337 2026 123; do
  NAME=yolo11m_e30_seed${SEED}
  echo "$(date '+%F %T') start $NAME" >> "$STATUS"
  yolo detect train model=$WTS/yolo11m.pt data=$DATA/dataset.yaml imgsz=480 epochs=30 batch=16 \
    seed=$SEED patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True \
    || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; continue; }
  for SP in val val2nd; do
    python3 $CODE/diag_selection.py --weights $RUNS/$NAME/weights/last.pt --data-dir $DATA \
      --split $SP --imgsz 480 --name ${NAME}_${SP} --out $RUNS/sweep_results.csv \
      >> "$RUNS/diag_${NAME}_$SP.log" 2>&1 \
      || echo "$(date '+%F %T') FAIL diag $NAME $SP" >> "$STATUS"
  done
  echo "$(date '+%F %T') done $NAME" >> "$STATUS"
done
echo "$(date '+%F %T') SEEDS11M_DONE" >> "$STATUS"
