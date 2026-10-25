#!/bin/bash
# 비드 박스 v4 재학습 (2026-10-24) — bbox_v4 = 2·3차 + 4차 (train ~2,430 / val ~410 / val2nd 70)
# 1) 480 재학습 (본명: 4차 편입판) 2) 640 1시드 스팟체크 (10-22 합의 — 해상도 고정의 마지막 확인)
# 에폭 30 (10-24 사용자 결정: 시간 여유 있으니 30으로 — 수렴 곡선 확인 후 다음 학습부터 감축)
set -u
DATA=/data/data/bbox_v4
RUNS=/data/runs/bbox_v4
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

for S in 480 640; do
  NAME=v4_s${S}_e30_seed7
  echo "$(date '+%F %T') start $NAME" >> "$STATUS"
  yolo detect train model=$CODE/yolo11s.pt data=$DATA/dataset.yaml imgsz=$S epochs=30 batch=16 \
    seed=7 patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True \
    || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; continue; }
  for SP in val val2nd; do
    python3 $CODE/diag_selection.py --weights $RUNS/$NAME/weights/last.pt --data-dir $DATA \
      --split $SP --imgsz $S --name ${NAME}_${SP} --out $RUNS/rules_v4.csv \
      >> "$RUNS/diag_${NAME}_$SP.log" 2>&1 \
      || echo "$(date '+%F %T') FAIL diag $NAME $SP" >> "$STATUS"
  done
  echo "$(date '+%F %T') done $NAME" >> "$STATUS"
done
echo "$(date '+%F %T') V4_DONE" >> "$STATUS"
