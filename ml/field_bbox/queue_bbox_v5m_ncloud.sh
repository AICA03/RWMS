#!/usr/bin/env bash
# bbox_v5 버전·스케일 조사 — 480 고정 (2026-11-10, 팀장 승인 "바로 진행").
# 스케일 축(11 계열): 11n·11m·11l + 버전 축(s 고정): v8s·26s — 기존 11s 480 기준선과 합쳐
# n–s–m–l 사다리·v8s–11s–26s 사다리 완성. 시드 42/1337/2026, 레시피 v5 해상도 스캔과 동일.
# x 급 제외(10/23 전수조사: 전부 ok75 1장 실패·비용 3배·이득 σ 안 — 팀장 승인).
#
#   setsid nohup bash queue_bbox_v5m_ncloud.sh > queue_bbox_v5m.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_bbox
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
PY=/data/venv/bin/python3
YOLO=/data/venv/bin/yolo
DATA=/data/kdh/field_bbox/bbox_v5
RUNS=/data/kdh/field_bbox/runs_bbox
WORKLIST=$RUNS/worklist_v5m.txt
LOCK=$RUNS/worklist_v5m.lock
mkdir -p "$RUNS"
touch RUNNING_bbox_v5m_DO_NOT_STOP.txt

if [ ! -s "$WORKLIST" ] && [ ! -f "$RUNS/worklist_v5m.done" ]; then
  : > "$WORKLIST"
  for M in yolo11l yolo11m yolov8s yolo26s yolo11n; do   # 긴 런 우선
    for SEED in 42 1337 2026; do echo "$M $SEED" >> "$WORKLIST"; done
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
    local job M SEED TAG
    job=$(pop_job)
    [ -z "$job" ] && { echo "[$(date +%H:%M:%S)] gpu$gpu 워크리스트 비음 — 종료"; break; }
    set -- $job; M=$1; SEED=$2
    TAG=${M#yolo}
    local NAME=v5m_${TAG}_480_s${SEED}
    local OUT=$RUNS/$NAME
    if [ -f "$OUT/EVAL_DONE" ]; then echo "skip $NAME"; continue; fi
    echo "[$(date '+%F %H:%M:%S')] gpu$gpu start $NAME"
    CUDA_VISIBLE_DEVICES=$gpu $YOLO detect train model=/data/kdh/field_bbox/$M.pt \
        data=$DATA/dataset.yaml imgsz=480 epochs=30 batch=16 seed=$SEED \
        patience=0 deterministic=True workers=4 project=$RUNS name=$NAME exist_ok=True \
      || { echo "[$(date '+%F %H:%M:%S')] gpu$gpu FAIL train $NAME"; continue; }
    local ok=1
    for SPL in val val2nd; do
      CUDA_VISIBLE_DEVICES=$gpu $PY diag_selection.py --weights $OUT/weights/last.pt \
          --data-dir $DATA --split $SPL --imgsz 480 --name ${NAME}_${SPL} \
          --out $OUT/rules.csv >> $OUT/diag_$SPL.log 2>&1 \
        || { echo "[$(date '+%F %H:%M:%S')] gpu$gpu FAIL diag $NAME $SPL"; ok=0; }
    done
    [ "$ok" = 1 ] && touch "$OUT/EVAL_DONE"
    echo "[$(date '+%F %H:%M:%S')] gpu$gpu done  $NAME"
  done
}

for gpu in 0 1 2 3; do
  sleep $((gpu * 60)) 2>/dev/null
  run_worker "$gpu" >> "$RUNS/lane_v5m_gpu$gpu.log" 2>&1 &
done
wait
touch "$RUNS/worklist_v5m.done"
grep -h -E "done|FAIL" "$RUNS"/lane_v5m_gpu*.log | sort
touch DONE_bbox_v5m
rm -f RUNNING_bbox_v5m_DO_NOT_STOP.txt
echo "== bbox_v5m 큐 완료 $(date) =="
