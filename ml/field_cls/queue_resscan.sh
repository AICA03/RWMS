#!/usr/bin/env bash
# ⑤ v234 해상도 스캔 — 10/27 팀장 확정 신규 계획의 1단계 (현행 크롭·11n 고정)
#    224/360/480/640/800 × 시드 3. 320 지점은 v234 기준선(시드 5)을 재사용한다.
#    800 포함 근거: 크롭 짧은 변 중앙값 1,615px · 800 미만 16.5% (10-27 로컬 전수 실측 2,791장)
#    이후: 비율 4-arm(직사각 4:3 · 패딩 · 크롭 · 왜곡) → 교호작용 스팟체크 → 버전×스케일 3단
#
#   단독 실행: (setsid nohup bash /data/field_cls/queue_resscan.sh > /data/field_cls/queue_res.log 2>&1 < /dev/null &)
#   (10/27 밤에는 queue_v234.sh 체인이 HOLD_GRID 를 보고 이 스크립트로 exec 전환)
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

SRCS="/data/field_cls/dataset_v2 /data/field_cls/dataset_v3 /data/field_cls/dataset_v4"

for d in runs_cls/v234_*/; do
  [ -d "$d" ] || continue
  [ -f "${d}metrics.json" ] || { echo "partial 제거 $d"; rm -rf "$d"; }
done

for res in 224 360 480 640 800; do
  for seed in 42 1337 2026; do
    out="runs_cls/v234_11n_${res}_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%H:%M:%S)] start $out"
    python3 train_field_cls.py --model yolo11n-cls.pt --data ds_v234 --imgsz "$res" \
      --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
      && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src $SRCS \
           --imgsz "$res" --device 0 --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
  done
done
touch DONE_v234_resscan
echo "== v234 해상도 스캔 완료 $(date) =="
