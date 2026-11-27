#!/bin/bash
# 비드 박스 확정 측정 — 480/640/960 × 시드 5개(전체 학습셋) + 5-fold(시드 42).
# 평가는 diag_selection.py 로 4개 선택 규칙 전부 CSV 집계 (공식 val 70 공통 + fold 보류분).
# 파드에서: setsid nohup bash queue_seeds_folds.sh >> /data/runs/bbox_v2/queue2.log 2>&1 < /dev/null &
set -u
DATA=/data/data/bbox_v2
RUNS=/data/runs/bbox_v2
CODE=/data/fp_output/field_bbox
STATUS=$RUNS/status2.txt
mkdir -p "$RUNS"

train_eval () {  # $1 name  $2 data_yaml  $3 imgsz  $4 seed  $5 held_txt(없으면 -)
  local NAME=$1 YAML=$2 S=$3 SEED=$4 HELD=$5
  echo "$(date '+%F %T') start $NAME" >> "$STATUS"
  yolo detect train model=yolo11s.pt data=$YAML imgsz=$S epochs=120 batch=8 seed=$SEED \
    patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True \
    || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; return; }
  python3 $CODE/diag_selection.py --weights $RUNS/$NAME/weights/last.pt --data-dir $DATA \
    --split val --imgsz $S --name ${NAME}_val --out $RUNS/results2.csv >> $RUNS/eval2.log 2>&1 \
    || echo "$(date '+%F %T') FAIL eval-val $NAME" >> "$STATUS"
  if [ "$HELD" != "-" ]; then
    python3 $CODE/diag_selection.py --weights $RUNS/$NAME/weights/last.pt --data-dir $DATA \
      --split train --files $HELD --imgsz $S --name ${NAME}_held --out $RUNS/results2.csv \
      >> $RUNS/eval2.log 2>&1 \
      || echo "$(date '+%F %T') FAIL eval-held $NAME" >> "$STATUS"
  fi
  echo "$(date '+%F %T') done $NAME" >> "$STATUS"
}

for S in 480 640 960; do
  # 시드 42 는 1단계 스캔 런(s_${S})과 동일 조건(deterministic)이라 재학습 없이 재평가만 한다
  python3 $CODE/diag_selection.py --weights $RUNS/s_${S}/weights/last.pt --data-dir $DATA \
    --split val --imgsz $S --name s${S}_seed42_val --out $RUNS/results2.csv >> $RUNS/eval2.log 2>&1 \
    || echo "$(date '+%F %T') FAIL eval-val s${S}_seed42" >> "$STATUS"
  for SEED in 1337 2026 7 123; do
    train_eval s${S}_seed${SEED} $DATA/dataset.yaml $S $SEED -
  done
done
for S in 480 640 960; do
  for K in 0 1 2 3 4; do
    train_eval s${S}_f${K} $DATA/folds/fold${K}.yaml $S 42 $DATA/folds/fold${K}_held.txt
  done
done
echo "$(date '+%F %T') ALL_DONE2" >> "$STATUS"
