#!/usr/bin/env bash
# 에폭 실험 — v2345 · 11n · 800 · str · 60에폭 · 5에폭마다 저장 · 시드 3 · 학습률은 건드리지 않는다
#   10/29 팀장 지시: "학습률은 돈 터치, 에폭만 늘려서 성능 개선 확인 + 변곡점 확인"(Intel 때 ultralytics
#   기본값이 최선이었던 경험). 기준선(queue_v2345_base.sh, 마커 DONE_v2345_baseline) 뒤에 이어 돈다.
#   (setsid nohup bash /data/field_cls/queue_eplr.sh > /data/field_cls/queue_eplr.log 2>&1 < /dev/null &)
# 옵티마이저만 AdamW 로 고정한다 — ultralytics auto 는 총 반복 수 10,000 초과(v2345 는 47에폭~)에서
#   MuSGD(lr 0.01) 로 조용히 바뀌어 에폭 효과와 섞이기 때문. 고정값 lr0 0.000833 = auto 가 30에폭에서
#   고르는 값(0.002*5/(4+nc8)) · momentum 0.9 · warmup_bias_lr 0 = auto 의 AdamW 와 같은 조건.
#   즉 기준선과 다른 것은 에폭 수(30→60)뿐이다.
# 재시작 안전: 완료 런(metrics.json)은 skip. 런 폴더를 지우지 않는다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

STR_SRC=/data/field_cls/dataset_v2345str
DS=ds_v2345str
EPOCHS=60

until [ -f DONE_v2345_baseline ]; do sleep 60; done
echo "[$(date +%H:%M:%S)] 기준선 완료 확인 — 에폭 ${EPOCHS} 실험 시작"

for seed in 42 1337 2026; do
  out="runs_cls/v2345_11n_800str_e${EPOCHS}_s${seed}"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
  echo "[$(date +%H:%M:%S)] start $out"
  python3 train_field_cls.py --model yolo11n-cls.pt --data "$DS" --imgsz 800 \
    --epochs $EPOCHS --seed "$seed" --device 0 --workers 2 --out "$out" \
    --optimizer AdamW --lr0 0.000833 --momentum 0.9 --warmup_bias_lr 0 --save_period 5 \
    || { echo "[$(date +%H:%M:%S)] FAIL  $out (train)"; continue; }
  # 중간 체크포인트 곡선 — ultralytics 는 epochN.pt 를 0부터 센 번호로 저장한다(완료 에폭 = N+1)
  for w in "$out"/weights/epoch*.pt; do
    [ -f "$w" ] || continue
    n=$(basename "$w" .pt); n=${n#epoch}
    [ -f "$out/metrics_ep${n}.json" ] && continue
    python3 eval_field_cls.py --weights "$w" --src "$STR_SRC" --imgsz 800 --device 0 \
      --out "$out/metrics_ep${n}.json" --preds "$out/preds_ep${n}.csv" \
      || echo "[$(date +%H:%M:%S)] FAIL  $out eval ep$n"
  done
  python3 eval_field_cls.py --weights "$out/weights/last.pt" --src "$STR_SRC" --imgsz 800 --device 0 \
    --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out (eval)"
done
touch DONE_e60
echo "== 에폭 60 실험 완료 $(date) =="
