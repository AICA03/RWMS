#!/bin/bash
# DSLR ablation — train 에서 DSLR 201장만 뺀 bbox_v3_nodslr · 480 · 시드 7/42/1337 (2026-10-23)
# 본 스캔의 같은 시드 480 run 과 짝지어 비교한다. scan_seeds_1022.sh 의 SCAN_DONE 대기 후 시작.
set -u
SRC=/data/data/bbox_v3
D=/data/data/bbox_v3_nodslr
RUNS=/data/runs/bbox_v3
CODE=/data/fp_output/field_bbox
STATUS=$RUNS/status.txt

until grep -q SCAN_DONE "$STATUS" 2>/dev/null; do sleep 60; done

mkdir -p $D/images $D/labels
for sp in train val val2nd; do
  [ -d $D/images/$sp ] || cp -al $SRC/images/$sp $D/images/$sp
  [ -d $D/labels/$sp ] || cp -al $SRC/labels/$sp $D/labels/$sp
done
rm -f $D/images/train/dslr_*.jpg $D/labels/train/dslr_*.txt
echo "$(date '+%F %T') nodslr train=$(ls $D/images/train | wc -l) (기대 1140)" >> "$STATUS"

cat > $D/dataset.yaml <<YAML
path: $D
train: images/train
val: images/val
names:
  0: bead
YAML

for SEED in 7 42 1337; do
  NAME=s480_e30_seed${SEED}_nodslr
  echo "$(date '+%F %T') start $NAME" >> "$STATUS"
  yolo detect train model=$CODE/yolo11s.pt data=$D/dataset.yaml imgsz=480 epochs=30 batch=16 \
    seed=$SEED patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True \
    || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; continue; }
  W=$RUNS/$NAME/weights/last.pt
  for SP in val val2nd; do
    python3 $CODE/diag_selection.py --weights $W --data-dir $D --split $SP --imgsz 480 \
      --name ${NAME}_${SP} --out $RUNS/rules.csv >> "$RUNS/diag_${NAME}_$SP.log" 2>&1 \
      || echo "$(date '+%F %T') FAIL diag $NAME $SP" >> "$STATUS"
  done
  echo "$(date '+%F %T') done $NAME" >> "$STATUS"
done
echo "$(date '+%F %T') ABLATION_DONE" >> "$STATUS"
