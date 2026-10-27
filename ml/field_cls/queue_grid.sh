#!/usr/bin/env bash
# ③ 버전×스케일 격자 — v8/11/26 × n/s/m/l/x = 15모델 × 시드 3, 확정 해상도·확정 입력 방식으로
#
#   RES=480 DATA=ds_v23pad PREFIX=v23pad setsid nohup bash /data/field_cls/queue_grid.sh > /data/field_cls/queue_grid.log 2>&1 < /dev/null &
#   (정사각이 이겼으면 DATA=ds_v23 PREFIX=v23)
#
# 러닝 네이밍이 해상도 스캔·레터박스 런과 같아서(prefix_model_res_seed) 이미 돈 조건은 자동 skip 된다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
RES=${RES:?확정 해상도} DATA=${DATA:?ds_v23 또는 ds_v23pad} PREFIX=${PREFIX:?v23 또는 v23pad}

if [ "$DATA" = "ds_v23pad" ]; then
  SRCS="/data/field_cls/dataset_v23pad"
else
  SRCS="/data/field_cls/dataset_v2 /data/field_cls/dataset_v3"
fi

MODELS="yolov8n-cls.pt yolov8s-cls.pt yolov8m-cls.pt yolov8l-cls.pt yolov8x-cls.pt \
yolo11n-cls.pt yolo11s-cls.pt yolo11m-cls.pt yolo11l-cls.pt yolo11x-cls.pt \
yolo26n-cls.pt yolo26s-cls.pt yolo26m-cls.pt yolo26l-cls.pt yolo26x-cls.pt"

for m in $MODELS; do
  tag=${m%-cls.pt}; tag=${tag#yolo}   # yolov8n→v8n · yolo11m→11m · yolo26x→26x
  for seed in 42 1337 2026; do
    out="runs_cls/${PREFIX}_${tag}_${RES}_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%H:%M:%S)] start $out"
    python3 train_field_cls.py --model "$m" --data "$DATA" --imgsz "$RES" \
      --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
      && python3 eval_field_cls.py --weights "$out/weights/last.pt" \
           --src $SRCS --imgsz "$RES" --device 0 \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
  done
done
touch DONE_grid
echo "== 버전×스케일 격자 완료 $(date) =="
