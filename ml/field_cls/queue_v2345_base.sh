#!/usr/bin/env bash
# v2345 기준선 — 11n · 800 · str · 30에폭 · 시드 3 (세대 다리 + 시연 후보)
#   10/29 팀장 결정: 촘촘 스캔 종료 후 v5 편입(v2345)으로 전환. 레시피는 ⑥⑧ 확정 800·str 그대로.
#   (setsid nohup bash /data/field_cls/queue_v2345_base.sh > /data/field_cls/queue_v2345_base.log 2>&1 < /dev/null &)
# 재시작 안전: 완료 런(metrics.json)은 skip. 런 폴더를 지우지 않는다.
# 선행: make_stretch_copies.py --src dataset_v2..v5 --out dataset_v2345str (로그 make_v2345str.log) 가 돌고 있어야 한다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

STR_SRC=/data/field_cls/dataset_v2345str
DS=ds_v2345str

# 왜곡 사본 생성이 끝날 때까지 대기 — 스크립트가 split 마다 "train: ..." "val: ..." 한 줄씩 찍는다
until grep -q "^val: " make_v2345str.log 2>/dev/null; do sleep 30; done
echo "[$(date +%H:%M:%S)] 사본 완료: $(tr '\n' ' ' < make_v2345str.log)"

if [ ! -d "$DS" ]; then
  python3 build_cls_dataset.py --src "$STR_SRC" --out "$DS" || exit 1
fi
for c in good porosity crack overlap burnthrough overconvex missing offweld; do
  echo -n "$c train=$(ls $DS/train/$c 2>/dev/null | wc -l) val=$(ls $DS/val/$c 2>/dev/null | wc -l) · "
done; echo

for seed in 42 1337 2026; do
  out="runs_cls/v2345_11n_800str_s${seed}"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
  echo "[$(date +%H:%M:%S)] start $out"
  python3 train_field_cls.py --model yolo11n-cls.pt --data "$DS" --imgsz 800 \
    --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
    && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src "$STR_SRC" \
         --imgsz 800 --device 0 --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
done
touch DONE_v2345_baseline
echo "== v2345 기준선 완료 $(date) =="
