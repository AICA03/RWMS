#!/usr/bin/env bash
# ⑧ 정상:결함 비율 촘촘 스캔 — 신규 3점(70/78/80%) × 시드 3 (10/28 팀장 지시).
#    기존 5점(33/50/66/75/83.2)과 중첩 사슬 유지 → 측정 결과 전부 재활용, 8점 곡선 완성.
#    목적: 정확도·macro F1 기준 급락 지점 탐지 (과검·미검은 작동점 트레이드오프로 보류).
#    320·크롭·30에폭·11n 고정 — 1차 스캔과 동일 레시피(비교 가능성).
#
#   (setsid nohup bash -c 'until [ -f /data/field_cls/DONE_aspect_v234_800 ]; do sleep 120; done; bash /data/field_cls/queue_balance2.sh > /data/field_cls/queue_bal2.log 2>&1' < /dev/null &)
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
SRCS="/data/field_cls/dataset_v2 /data/field_cls/dataset_v3 /data/field_cls/dataset_v4"

python3 make_balance_sets2.py || exit 1

for d in runs_cls/v234bal70_* runs_cls/v234bal78_* runs_cls/v234bal80_*; do
  [ -d "$d" ] || continue
  [ -f "${d}/metrics.json" ] || { echo "partial 제거 $d"; rm -rf "$d"; }
done

for bal in 70 78 80; do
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
touch DONE_v234_balance2
echo "== 비율 촘촘 스캔 완료 $(date) =="
