#!/usr/bin/env bash
# 인접 세대 비교용 — v2 기준선 모델 5개를 v2+v3 검증셋(165장)으로 재평가 (추론만, 학습 없음)
#   setsid nohup bash /data/field_cls/eval_v2_on165.sh > /data/field_cls/eval165.log 2>&1 < /dev/null &
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
for s in 42 1337 2026 7 123; do
  out="runs_cls/v2_11n_224_s${s}"
  if [ -f "$out/metrics_val165.json" ]; then echo "skip $out"; continue; fi
  python3 eval_field_cls.py --weights "$out/weights/last.pt" \
    --src /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 --imgsz 224 --device 0 \
    --out "$out/metrics_val165.json" --preds "$out/preds_val165.csv" \
    && echo "done $out" || echo "FAIL $out"
done
touch DONE_v2_on165
echo "== v2 모델 val165 재평가 완료 $(date) =="
