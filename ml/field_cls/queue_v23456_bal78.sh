#!/usr/bin/env bash
# 비율 스캔 증분 — 3.5:1(bal78) × 시드 3 = 3런 (11/5 밤 팀장 지시, ~23:10 종료 설계)
# 신규 ds 라 train.cache 첫 생성 경합을 피하려고 레인 120초 시차. 완료 런(metrics.json) skip.
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v23456_bal78.sh > queue_bal78.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
SRCS=/data/kdh/field_cls/dataset_v23456

$PY make_balance_v23456b.py || exit 1

run_one() {  # $1 = GPU, $2 = 시드, $3 = 시작 지연(초)
  sleep "$3"
  out="runs_cls/v23456bal78_26s_1120rectS_s$2"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; return; fi
  echo "[$(date +%H:%M:%S)] gpu$1 start $out"
  CUDA_VISIBLE_DEVICES=$1 $PY train_field_cls.py --model yolo26s-cls.pt \
      --data ds_v23456bal78 --imgsz 1120 --rect 1493 1120 \
      --epochs 30 --seed "$2" --device 0 --workers 4 --out "$out" \
    && CUDA_VISIBLE_DEVICES=$1 $PY eval_field_cls.py --weights "$out/weights/last.pt" \
         --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 \
         --exclude "작업 누락" "편용접" \
         --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] gpu$1 done  $out" || echo "[$(date +%H:%M:%S)] gpu$1 FAIL  $out"
}

run_one 0 42 0     >> lane_bal78_gpu0.log 2>&1 &
run_one 1 1337 120 >> lane_bal78_gpu1.log 2>&1 &
run_one 2 2026 240 >> lane_bal78_gpu2.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_bal78_gpu*.log | sort
touch DONE_bal78
echo "== bal78 증분 완료 $(date) =="
