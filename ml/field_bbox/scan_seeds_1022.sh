#!/bin/bash
# 해상도 정식 재스캔 2부 — 시드 42/1337/2026/123 x 480/640/960 (시드 7은 queue_retrain_1022.sh 가 담당)
# queue_retrain_1022.sh 의 ALL_DONE 을 기다렸다가 시작한다. 시드-우선 순서: 아침에 중단돼도
# 완료된 시드 수만큼 3해상도 완전 세트가 남아 분석 가능하다.
set -u
DATA=/data/data/bbox_v3
RUNS=/data/runs/bbox_v3
CODE=/data/fp_output/field_bbox
STATUS=$RUNS/status.txt

until grep -q ALL_DONE "$STATUS" 2>/dev/null; do sleep 60; done

for SEED in 42 1337 2026 123; do
  for S in 480 640 960; do
    NAME=s${S}_e30_seed${SEED}
    echo "$(date '+%F %T') start $NAME" >> "$STATUS"
    yolo detect train model=$CODE/yolo11s.pt data=$DATA/dataset.yaml imgsz=$S epochs=30 batch=16 \
      seed=$SEED patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True \
      || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; continue; }
    W=$RUNS/$NAME/weights/last.pt
    for SP in val val2nd; do
      python3 $CODE/diag_selection.py --weights $W --data-dir $DATA --split $SP --imgsz $S \
        --name ${NAME}_${SP} --out $RUNS/rules.csv >> "$RUNS/diag_${NAME}_$SP.log" 2>&1 \
        || echo "$(date '+%F %T') FAIL diag $NAME $SP" >> "$STATUS"
    done
    echo "$(date '+%F %T') done $NAME" >> "$STATUS"
  done
done
echo "$(date '+%F %T') SCAN_DONE" >> "$STATUS"
