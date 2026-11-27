#!/usr/bin/env bash
# bbox_v5 해상도 스캔 — ncloud weld-gpu(L4×4) 동적 워커 4레인 (2026-11-09, 팀장 승인).
# {480,640,960,1280} × 시드 {42,1337,2026} = 12런 · yolo11s · 30에폭 · batch 16 · 기본 증강.
# v4 레시피(queue_retrain_v4_1024.sh)와 다른 인자: workers 0→4 (32vCPU/4레인 — 12런 내 동일,
# v4와는 데이터가 달라 증강 순서 비교 불가이므로 비교성 훼손 없음), save_period=5 는 480 만
# (에폭 곡선 진단 — 10/30 cls 정책 패턴). 평가는 v4와 동일: diag_selection.py (val·val2nd).
#
# 워크리스트: 긴 런(1280) 우선 pop — 640 은 맨 뒤 + CUTOFF_EPOCH 지나면 시작 안 함
# (팀장 조건 11/9: "640 은 09시 전에 끝나는 경우에만"). 재시작 안전: EVAL_DONE 마커 skip.
#
#   CUTOFF_EPOCH=... setsid nohup bash queue_bbox_v5_ncloud.sh > queue_bbox_v5.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_bbox
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
PY=/data/venv/bin/python3
YOLO=/data/venv/bin/yolo
DATA=/data/kdh/field_bbox/bbox_v5
RUNS=/data/kdh/field_bbox/runs_bbox
CUTOFF_EPOCH=${CUTOFF_EPOCH:?640 시작 마감 epoch초}
WORKLIST=$RUNS/worklist_v5.txt
LOCK=$RUNS/worklist_v5.lock
mkdir -p "$RUNS"
touch RUNNING_bbox_v5_DO_NOT_STOP.txt

cat > $DATA/dataset.yaml <<YAML
path: $DATA
train: images/train
val: images/val
names:
  0: bead
YAML

if [ ! -s "$WORKLIST" ] && [ ! -f "$RUNS/worklist_v5.done" ]; then
  : > "$WORKLIST"
  for RES in 1280 960 480 640; do
    SP=0; [ "$RES" = 480 ] && SP=5
    for SEED in 42 1337 2026; do echo "$RES $SEED $SP" >> "$WORKLIST"; done
  done
fi

pop_job() {
  local job
  exec 9<>"$LOCK"
  flock 9
  job=$(head -n1 "$WORKLIST" 2>/dev/null || true)
  [ -n "$job" ] && sed -i '1d' "$WORKLIST"
  flock -u 9
  exec 9>&-
  echo "$job"
}

run_worker() {  # $1 = GPU
  local gpu=$1
  while true; do
    local job RES SEED SP
    job=$(pop_job)
    [ -z "$job" ] && { echo "[$(date +%H:%M:%S)] gpu$gpu 워크리스트 비음 — 종료"; break; }
    set -- $job; RES=$1; SEED=$2; SP=$3
    if [ "$RES" = 640 ] && [ "$(date +%s)" -ge "$CUTOFF_EPOCH" ]; then
      echo "[$(date +%H:%M:%S)] gpu$gpu 640 s$SEED 마감 지나 시작 안 함 (팀장 09시 조건)"
      continue
    fi
    local NAME=v5_s${RES}_e30_seed${SEED}
    local OUT=$RUNS/$NAME
    if [ -f "$OUT/EVAL_DONE" ]; then echo "skip $NAME"; continue; fi
    echo "[$(date '+%F %H:%M:%S')] gpu$gpu start $NAME"
    local EXTRA=""
    [ "$SP" != 0 ] && EXTRA="save_period=$SP"
    CUDA_VISIBLE_DEVICES=$gpu $YOLO detect train model=/data/kdh/field_bbox/yolo11s.pt \
        data=$DATA/dataset.yaml imgsz=$RES epochs=30 batch=16 seed=$SEED \
        patience=0 deterministic=True workers=4 project=$RUNS name=$NAME exist_ok=True $EXTRA \
      || { echo "[$(date '+%F %H:%M:%S')] gpu$gpu FAIL train $NAME"; continue; }
    local ok=1
    for SPL in val val2nd; do
      CUDA_VISIBLE_DEVICES=$gpu $PY diag_selection.py --weights $OUT/weights/last.pt \
          --data-dir $DATA --split $SPL --imgsz $RES --name ${NAME}_${SPL} \
          --out $OUT/rules.csv >> $OUT/diag_$SPL.log 2>&1 \
        || { echo "[$(date '+%F %H:%M:%S')] gpu$gpu FAIL diag $NAME $SPL"; ok=0; }
    done
    if [ "$SP" != 0 ]; then  # 에폭 곡선: 중간 체크포인트를 val 로만 평가
      for CK in $OUT/weights/epoch*.pt; do
        [ -e "$CK" ] || continue
        local CKN; CKN=$(basename "$CK" .pt)
        CUDA_VISIBLE_DEVICES=$gpu $PY diag_selection.py --weights "$CK" \
            --data-dir $DATA --split val --imgsz $RES --name ${NAME}_${CKN}_val \
            --out $OUT/rules_ckpt.csv >> $OUT/diag_ckpt.log 2>&1 \
          || echo "[$(date '+%F %H:%M:%S')] gpu$gpu FAIL ckpt $NAME $CKN"
      done
    fi
    [ "$ok" = 1 ] && touch "$OUT/EVAL_DONE"
    echo "[$(date '+%F %H:%M:%S')] gpu$gpu done  $NAME"
  done
}

for gpu in 0 1 2 3; do
  sleep $((gpu * 60)) 2>/dev/null
  run_worker "$gpu" >> "$RUNS/lane_v5_gpu$gpu.log" 2>&1 &
done
wait
touch "$RUNS/worklist_v5.done"
grep -h -E "done|FAIL|시작 안 함" "$RUNS"/lane_v5_gpu*.log | sort
touch DONE_bbox_v5
rm -f RUNNING_bbox_v5_DO_NOT_STOP.txt
echo "== bbox_v5 큐 완료 $(date) =="
