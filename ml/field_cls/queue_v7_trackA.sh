#!/usr/bin/env bash
# 트랙 A 재검증 — ds_v7(5클래스) · softmax(현행) · rectS 1120 · 30에폭 · 기본 하이퍼파라미터
# 오늘 범위(11/6 팀장 지시): 격자 승자 26s × 시드 42/1337/2026 = 3런 (GIST V100 직렬).
# 트랙 B(ncloud 26s·BCE×5시드)와 같은 데이터·입력으로 A/B 직접 비교. 26n·26m·11n 확장은 별도 지시 대기.
# 재시작 안전: 완료 런(metrics.json) skip. 평가 --batch 8(기본 64 OOM, 11/4 실측).
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
SRCS=/data/field_cls/dataset_v7

for m in yolo26s-cls.pt yolo26n-cls.pt yolo26m-cls.pt yolo11n-cls.pt; do
  tag=${m%-cls.pt}; tag=${tag#yolo}
  for seed in 42 1337 2026; do
    out="runs_cls/v7A_${tag}_1120rectS_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%F' '%H:%M:%S)] start $out"
    python3 train_field_cls.py --model "$m" --data ds_v7 --imgsz 1120 --rect 1493 1120 \
        --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
      && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src "$SRCS" \
           --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] done  $out" || echo "[$(date +%F' '%H:%M:%S)] FAIL  $out"
  done
done
touch DONE_v7_trackA
echo "== 트랙 A 재검증 완료 $(date) =="
