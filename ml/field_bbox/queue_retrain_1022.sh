#!/bin/bash
# 비드 박스 재학습 + 해상도 미니스캔 — bbox_v3 (2026-10-22 밤)
# 1순위 480(내일 프리필용) → 이어서 640, 960 (GPU 유휴 금지 — 해상도 재스캔 1차전).
# 에폭 30: 데이터 5.9배(229→1,341)이므로 총 업데이트는 기존 120에폭 런보다 많다.
# workers=0 고정 — workers=4 는 에폭1 교착 90분 실측(10-18).
# 파드에서:
#   setsid nohup bash /data/data/queue_retrain_1022.sh > /data/runs/bbox_v3/queue.log 2>&1 < /dev/null &
set -u
DATA=/data/data/bbox_v3
RUNS=/data/runs/bbox_v3
CODE=/data/fp_output/field_bbox
STATUS=$RUNS/status.txt
mkdir -p "$RUNS"

cat > $DATA/dataset.yaml <<YAML
path: $DATA
train: images/train
val: images/val
names:
  0: bead
YAML

for S in 480 640 960; do
  NAME=s${S}_e30_seed7
  echo "$(date '+%F %T') start $NAME" >> "$STATUS"
  yolo detect train model=$CODE/yolo11s.pt data=$DATA/dataset.yaml imgsz=$S epochs=30 batch=16 \
    seed=7 patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True \
    || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; continue; }
  echo "$(date '+%F %T') done train $NAME" >> "$STATUS"
  W=$RUNS/$NAME/weights/last.pt
  # 규칙 4종(conf/oracle/area/center) — 10-19 확정 수치는 center 규칙. val2nd 70장이 직접 비교용
  for SP in val val2nd; do
    python3 $CODE/diag_selection.py --weights $W --data-dir $DATA --split $SP --imgsz $S \
      --name ${NAME}_${SP} --out $RUNS/rules.csv >> "$RUNS/diag_${NAME}_$SP.log" 2>&1 \
      || echo "$(date '+%F %T') FAIL diag $NAME $SP" >> "$STATUS"
  done
  echo "$(date '+%F %T') done eval $NAME" >> "$STATUS"
done
echo "$(date '+%F %T') ALL_DONE" >> "$STATUS"
