#!/bin/bash
# 비드 박스 1단계 — yolo11s 해상도 스캔 (320/480/640/960/1280), 시드 42, 조기종료 없음.
# 파드에서: setsid nohup bash queue_scan.sh > /data/runs/bbox_v2/queue.log 2>&1 < /dev/null &
# 데이터: /data/data/bbox_v2 (dataset.yaml 포함) · 결과: /data/runs/bbox_v2
set -u
DATA=/data/data/bbox_v2
RUNS=/data/runs/bbox_v2
CODE=/data/fp_output/field_bbox
STATUS=$RUNS/status.txt
mkdir -p "$RUNS"

for S in 320 480 640 960 1280; do
  NAME=s_${S}
  echo "$(date '+%F %T') start $NAME" >> "$STATUS"
  yolo detect train model=yolo11s.pt data=$DATA/dataset.yaml imgsz=$S epochs=120 batch=8 \
    seed=42 patience=0 deterministic=True workers=4 project=$RUNS name=$NAME exist_ok=True \
    || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; continue; }
  python3 $CODE/eval_topiou.py --weights $RUNS/$NAME/weights/last.pt --data-dir $DATA \
    --split val --imgsz $S --name $NAME --out $RUNS/results.csv \
    >> "$RUNS/eval_$NAME.log" 2>&1 \
    || echo "$(date '+%F %T') FAIL eval $NAME" >> "$STATUS"
  echo "$(date '+%F %T') done $NAME" >> "$STATUS"
done
echo "$(date '+%F %T') ALL_DONE" >> "$STATUS"
