#!/usr/bin/env bash
# 해상도 곡선 완성 → 상위 해상도 × 가로세로비 교차 — v2345 · 11n · 30에폭 · 시드 3 (10/29 팀장 확정 3단계)
#   3a) 해상도 960 · 1120 (str 사본, 짧은 변 기준) — 기준선 800 str 과 합쳐 v2345 해상도 곡선
#   3b) 상위 해상도에서 rectS(4/3·RES × RES) · rectL(RES × 3/4·RES) 직사각 — str 은 3a 에서 이미 있음
#       해상도 후보가 3개(800·960·1120)뿐이라 기본은 셋 다 교차. 3a 결과를 보고 빼려면 3b 시작 전에
#       파일 RES_3B 에 남길 해상도를 적는다(예: echo "800 960" > /data/field_cls/RES_3B).
#   에폭 실험(마커 DONE_e60) 뒤에 이어 돈다.
#   (setsid nohup bash /data/field_cls/queue_resasp.sh > /data/field_cls/queue_resasp.log 2>&1 < /dev/null &)
# 런당 실측 기준(v2345·800·str): 에폭당 247초 → 약 130분. CPU(4코어 쿼터) 병목이라 해상도 증가분은 완만.
# 재시작 안전: 완료 런(metrics.json)은 skip. 런 폴더를 지우지 않는다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

STR_SRC=/data/field_cls/dataset_v2345str
DS_STR=ds_v2345str
DS_ORIG=ds_v2345
ORIG_SRCS="/data/field_cls/dataset_v2 /data/field_cls/dataset_v3 /data/field_cls/dataset_v4 /data/field_cls/dataset_v5"
SEEDS="42 1337 2026"

until [ -f DONE_e60 ]; do sleep 60; done
echo "[$(date +%H:%M:%S)] 에폭 실험 완료 확인 — 해상도·가로세로비 시작"

run_one () {  # run_one <out> <data> <eval_srcs> <res> [train/eval extra...]
  local out=$1 data=$2 srcs=$3 res=$4; shift 4
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; return; fi
  echo "[$(date +%H:%M:%S)] start $out"
  python3 train_field_cls.py --model yolo11n-cls.pt --data "$data" --imgsz "$res" \
    --epochs 30 --seed "$SEED" --device 0 --workers 2 --out "$out" "$@" \
    && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src $srcs \
         --imgsz "$res" --device 0 "$@" --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
}

# ── 3a) 해상도 960 · 1120 (str) ──
for RES in 960 1120; do
  for SEED in $SEEDS; do
    run_one "runs_cls/v2345_11n_${RES}str_s${SEED}" "$DS_STR" "$STR_SRC" "$RES"
  done
done
touch DONE_v2345_res
echo "== 해상도 960·1120 완료 $(date) =="

# ── 3b) 상위 해상도 × 직사각 両사이즈 ──
RES3B=$(cat RES_3B 2>/dev/null || echo "800 960 1120")
echo "[$(date +%H:%M:%S)] 3b 해상도 후보: $RES3B"
for RES in $RES3B; do
  W=$(python3 -c "print(int(round($RES*4/3)))")
  H=$(python3 -c "print(int(round($RES*3/4)))")
  for SEED in $SEEDS; do
    run_one "runs_cls/v2345_11n_${RES}rectS_s${SEED}" "$DS_ORIG" "$ORIG_SRCS" "$RES" --rect "$W" "$RES"
    run_one "runs_cls/v2345_11n_${RES}rectL_s${SEED}" "$DS_ORIG" "$ORIG_SRCS" "$RES" --rect "$RES" "$H"
  done
done
touch DONE_v2345_resasp
echo "== 해상도×가로세로비 교차 완료 $(date) =="
