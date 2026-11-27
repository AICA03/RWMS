#!/usr/bin/env bash
# 에폭 실험 — v2345 · 11n · 800 · str · 60에폭 · 5에폭마다 저장 · 시드 3 · 하이퍼파라미터는 ultralytics 기본값 그대로
#   10/29 팀장 지시: "학습률은 건드리지 않는다. 고정도 하지 말고 ultralytics 가 최적화해 둔 기본값으로."
#   기준선(queue_v2345_base.sh, 마커 DONE_v2345_baseline)과 다른 것은 --epochs 60 과 --save_period 5
#   (체크포인트 저장 주기, 학습 자체에는 영향 없음) 뿐이다.
#   (setsid nohup bash /data/field_cls/queue_eplr.sh > /data/field_cls/queue_eplr.log 2>&1 < /dev/null &)
# 참고(사실 기록, 10/29 13:40 정정): ultralytics optimizer=auto 는 iterations > 10,000 이면 AdamW 대신 MuSGD 를
#   고르는데, iterations = ceil(학습 장수 / max(batch, nbs=64)) × epochs 다(engine/trainer.py 304행 실측).
#   v2345 3,464장·batch 16 → 에폭당 55회 → 60에폭 = 3,300 < 10,000 이라 이 런도 기준선과 같은
#   AdamW(lr 0.000833) 로 돈다. (앞서 "217회×60 = 13,020 → MuSGD" 로 적은 것은 nbs 를 빼먹은 오산이었다.)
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
    --epochs $EPOCHS --seed "$seed" --device 0 --workers 2 --out "$out" --save_period 5 \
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
