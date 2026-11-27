#!/bin/bash
# 밤 체인 (2026-10-25): ① v4 시드 확정 4런 (채택 교체 판정용) ② 증강 스크리닝 5런 (시드 7)
# 증강 유효성은 1에폭 극단 설정의 train_batch 시각 검증으로 확인됨(10-25) — 회전·모자이크·플립 전부 적용됨.
# 기준선(aug 기본값) = v4_s480_e30_seed7 재사용.
set -u
DATA=/data/data/bbox_v4
RUNS=/data/runs/bbox_v4
CODE=/data/fp_output/field_bbox
STATUS=$RUNS/status.txt

run_one () {
  NAME=$1; shift
  echo "$(date '+%F %T') start $NAME" >> "$STATUS"
  yolo detect train model=$CODE/yolo11s.pt data=$DATA/dataset.yaml imgsz=480 epochs=30 batch=16 \
    patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True "$@" \
    || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; return; }
  for SP in val val2nd; do
    python3 $CODE/diag_selection.py --weights $RUNS/$NAME/weights/last.pt --data-dir $DATA \
      --split $SP --imgsz 480 --name ${NAME}_${SP} --out $RUNS/rules_v4.csv > /dev/null 2>&1
  done
  echo "$(date '+%F %T') done $NAME" >> "$STATUS"
}

# ① 시드 확정 (기본 증강)
for SEED in 42 1337 2026 123; do
  run_one v4_s480_e30_seed${SEED} seed=${SEED}
done
echo "$(date '+%F %T') SEEDS_V4_DONE" >> "$STATUS"

# ② 증강 스크리닝 (시드 7 고정)
run_one aug_nomosaic  seed=7 mosaic=0.0
run_one aug_rot10     seed=7 degrees=10
run_one aug_hsv       seed=7 hsv_s=0.9 hsv_v=0.6
run_one aug_scale07   seed=7 scale=0.7
run_one aug_rot10hsv  seed=7 degrees=10 hsv_s=0.9 hsv_v=0.6
echo "$(date '+%F %T') AUG_DONE" >> "$STATUS"
