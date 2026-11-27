#!/usr/bin/env bash
# ④ v234 체인 — 확정 입력 레시피(320 · 정사각, 10/27 레터박스 짝 비교로 확정)
#    빌드 → ① v23 모델 val410 재평가(인접 비교, 추론만) → ② v234 기준선(11n·320·시드5)
#    → ③ 버전×스케일 격자 1단(15모델·시드42 — 11n_s42 는 ②와 같은 이름이라 skip)
#
#   (setsid nohup bash /data/field_cls/queue_v234.sh > /data/field_cls/queue_v234.log 2>&1 < /dev/null &)
#
# 재시작 안전: 완료 런(metrics.json)은 건너뛰고, 시작 시 미완 v234 런 폴더는 지운다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

SRCS="/data/field_cls/dataset_v2 /data/field_cls/dataset_v3 /data/field_cls/dataset_v4"
SEEDS5="42 1337 2026 7 123"

for d in runs_cls/v234_*/; do
  [ -d "$d" ] || continue
  [ -f "${d}metrics.json" ] || { echo "partial 제거 $d"; rm -rf "$d"; }
done

if [ ! -d ds_v234 ]; then
  python3 build_cls_dataset.py --src $SRCS --out ds_v234 || exit 1
fi

# ── 1) v23 모델 val 410 재평가 — 레시피 일치(320·시드3) + 세대 기준선(224·시드5) ──
for s in 42 1337 2026; do
  out="runs_cls/v23_11n_320_s${s}"
  if [ -f "$out/metrics_val410.json" ]; then echo "skip $out val410"; continue; fi
  python3 eval_field_cls.py --weights "$out/weights/last.pt" \
    --src $SRCS --imgsz 320 --device 0 \
    --out "$out/metrics_val410.json" --preds "$out/preds_val410.csv" \
    && echo "done $out val410" || echo "FAIL $out val410"
done
for s in $SEEDS5; do
  out="runs_cls/v23_11n_224_s${s}"
  if [ -f "$out/metrics_val410.json" ]; then echo "skip $out val410"; continue; fi
  python3 eval_field_cls.py --weights "$out/weights/last.pt" \
    --src $SRCS --imgsz 224 --device 0 \
    --out "$out/metrics_val410.json" --preds "$out/preds_val410.csv" \
    && echo "done $out val410" || echo "FAIL $out val410"
done
touch DONE_v23_on410
echo "== v23 모델 val410 재평가 완료 $(date) =="

# ── 2) v234 기준선: 11n · 320 · 시드 5 ──────────────────────────────
for seed in $SEEDS5; do
  out="runs_cls/v234_11n_320_s${seed}"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
  echo "[$(date +%H:%M:%S)] start $out"
  python3 train_field_cls.py --model yolo11n-cls.pt --data ds_v234 --imgsz 320 \
    --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
    && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src $SRCS \
         --imgsz 320 --device 0 --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
done
touch DONE_v234_baseline
echo "== v234 기준선 완료 $(date) =="

# ── 3) 격자 1단: 15모델 · 시드 42 (10/27 팀장 확정 3단 절차의 1단) ──
RES=320 DATA=ds_v234 PREFIX=v234 SEEDS=42 SRCS="$SRCS" bash queue_grid.sh
echo "== v234 체인(재평가+기준선+격자1단) 완료 $(date) =="
