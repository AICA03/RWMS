#!/usr/bin/env bash
# ②.5 가로세로비 짝 비교 — 승자 해상도(RES)에서 정사각(기존 스캔 런) vs 패딩 4:3 (신규 3런)
#
#   RES=480 setsid nohup bash /data/field_cls/queue_letterbox.sh > /data/field_cls/queue_pad.log 2>&1 < /dev/null &
#
# 정사각 쪽 비교 상대는 해상도 스캔의 v23_11n_${RES}_s{42,1337,2026} 런을 그대로 쓴다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
RES=${RES:?승자 해상도를 RES= 로 지정하세요}

if [ ! -f dataset_v23pad/val_manifest.csv ]; then
  python3 make_letterbox_copies.py --src /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 \
    --out /data/field_cls/dataset_v23pad || exit 1
fi
if [ ! -d ds_v23pad ]; then
  python3 build_cls_dataset.py --src /data/field_cls/dataset_v23pad --out ds_v23pad || exit 1
fi

for seed in 42 1337 2026; do
  out="runs_cls/v23pad_11n_${RES}_s${seed}"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
  echo "[$(date +%H:%M:%S)] start $out"
  python3 train_field_cls.py --model yolo11n-cls.pt --data ds_v23pad --imgsz "$RES" \
    --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
    && python3 eval_field_cls.py --weights "$out/weights/last.pt" \
         --src /data/field_cls/dataset_v23pad --imgsz "$RES" --device 0 \
         --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
done
touch DONE_v23pad
echo "== 레터박스 짝 비교 완료 $(date) =="
