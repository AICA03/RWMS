#!/usr/bin/env bash
# ③ 버전×스케일 — 3단 절차(10/27 팀장 확정): 시드1 스크리닝 15모델 → 상위 5개 시드3 → 상위 3개 시드5
# 같은 이름 런은 skip 되므로 단계마다 SEEDS·MODELS 만 바꿔 다시 발사하면 된다.
#
#   1단: RES=480 DATA=ds_v234pad PREFIX=v234pad SEEDS=42 setsid nohup bash queue_grid.sh > queue_grid1.log 2>&1 < /dev/null &
#   2단: ... SEEDS="42 1337 2026" MODELS="yolo11m-cls.pt ..."(상위 5)
#   3단: ... SEEDS="42 1337 2026 7 123" MODELS="..."(상위 3)
set -u
cd /data/field_cls
# 10/27 팀장 계획 변경: 격자는 해상도·비율 레시피 확정 후로 보류. HOLD_GRID 가 있으면
# 격자 대신 해상도 스캔(queue_resscan.sh)으로 전환한다. 격자 재개 시 HOLD_GRID 를 지운다.
if [ -f /data/field_cls/HOLD_GRID ]; then
  echo "HOLD_GRID — 격자 보류, 해상도 스캔으로 전환 $(date)"
  exec bash /data/field_cls/queue_resscan.sh
fi
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
RES=${RES:?확정 해상도} DATA=${DATA:?빌드 폴더} PREFIX=${PREFIX:?런 접두사}
SEEDS=${SEEDS:-"42"}

SRCS=${SRCS:?평가 매니페스트 루트(공백 구분, 예: /data/field_cls/dataset_v234pad)}

MODELS=${MODELS:-"yolov8n-cls.pt yolov8s-cls.pt yolov8m-cls.pt yolov8l-cls.pt yolov8x-cls.pt \
yolo11n-cls.pt yolo11s-cls.pt yolo11m-cls.pt yolo11l-cls.pt yolo11x-cls.pt \
yolo26n-cls.pt yolo26s-cls.pt yolo26m-cls.pt yolo26l-cls.pt yolo26x-cls.pt"}

for m in $MODELS; do
  tag=${m%-cls.pt}; tag=${tag#yolo}   # yolov8n→v8n · yolo11m→11m · yolo26x→26x
  for seed in $SEEDS; do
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
