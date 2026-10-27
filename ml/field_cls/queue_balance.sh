#!/usr/bin/env bash
# ⑥ 정상:결함 비율 미니 스캔 — 50/66/75% × 시드 3 (320·크롭·30에폭 고정)
#    비교 상대 = v234 기준선(정상 83.2%, 이미 측정). 판정은 val 410 스윕 곡선.
#    10/28 팀장 확정 — 해상도 스캔 직후 투입, 결과로 이후 캐스케이드의 데이터셋 결정.
#
#   (setsid nohup bash /data/field_cls/queue_balance.sh > /data/field_cls/queue_bal.log 2>&1 < /dev/null &)
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
SRCS="/data/field_cls/dataset_v2 /data/field_cls/dataset_v3 /data/field_cls/dataset_v4"

python3 make_balance_sets.py || exit 1

for d in runs_cls/v234bal*/; do
  [ -d "$d" ] || continue
  [ -f "${d}metrics.json" ] || { echo "partial 제거 $d"; rm -rf "$d"; }
done

for bal in 50 66 75; do
  for seed in 42 1337 2026; do
    out="runs_cls/v234bal${bal}_11n_320_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%H:%M:%S)] start $out"
    python3 train_field_cls.py --model yolo11n-cls.pt --data "ds_v234bal${bal}" --imgsz 320 \
      --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
      && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src $SRCS \
           --imgsz 320 --device 0 --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
  done
done
touch DONE_v234_balance
echo "== 비율 미니 스캔 완료 $(date) =="
