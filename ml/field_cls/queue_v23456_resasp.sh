#!/usr/bin/env bash
# v23456 해상도×가로세로비 교차 3×3 — 11n · 30에폭 · 시드 3 (10/31 00:05 팀장 지시: "v6까지 데이터로 해상도×가로세로비 실험부터, 지금 당장")
#   열 1 str : 800(기준선 겸함, --save_period 1 — 매 에폭 체크포인트 + 하네스 평가 = 에폭 결정용 전체 곡선) · 960 · 1120 — 왜곡 사본 ds_v23456str
#   에폭 게이트(10/31 00:30 팀장): 기준선 곡선을 보고 30보다 줄일 수 있으면 줄인다 → 기준선 뒤 파일 EPOCHS_v23456 이 생길 때까지 대기,
#     나머지 24런은 그 값으로 돈다(예: echo 20 > /data/field_cls/EPOCHS_v23456). 30 이 아니면 런 이름에 _e{N} 이 붙는다.
#   열 2·3 rect: 해상도별 rectS(4/3·RES × RES) · rectL(RES × 3/4·RES) — 원본 크롭 ds_v23456 + --rect (학습·평가 동일 경로)
#   선행: queue_v23456.sh 가 만든 dataset_v23456 · dataset_v23456str · ds_v23456str(7클래스). ds_v23456 은 이 스크립트가 만든다.
#   고아 런: queue_v23456.sh 를 10/31 00:00 에 끊어 v23456_11n_800str_s42 학습이 평가 없이 홀로 돌고 있다 → 끝나길 기다렸다가 평가만 붙인다.
#   (setsid nohup bash /data/field_cls/queue_v23456_resasp.sh > /data/field_cls/queue_v23456_resasp.log 2>&1 < /dev/null &)
# 재시작 안전: 완료 런(metrics.json) skip · 학습만 끝난 런(last.pt + results.csv 30행)은 평가만. 런 폴더를 지우지 않는다.
# 버전×스케일 격자는 이어 붙이지 않는다 — 3×3 종료 후 팀장 결정.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

ORIG=/data/field_cls/dataset_v23456
STR=/data/field_cls/dataset_v23456str
DS_STR=ds_v23456str
DS_ORIG=ds_v23456
SEEDS="42 1337 2026"
EXTRA_TRAIN=""
EP=30      # 기준선은 30 고정. 게이트 뒤 EPOCHS_v23456 값으로 바뀐다
SUF=""

if [ ! -d "$DS_ORIG" ]; then
  python3 build_cls_dataset.py --src "$ORIG" --out "$DS_ORIG" || exit 1
  rmdir "$DS_ORIG/train/overlap" "$DS_ORIG/val/overlap" 2>/dev/null   # 데이터에 없는 클래스 — 7클래스 유지
fi
for d in $DS_STR $DS_ORIG; do
  echo -n "$d: "
  for c in good porosity crack burnthrough overconvex missing offweld; do
    echo -n "$c $(ls $d/train/$c | wc -l)/$(ls $d/val/$c | wc -l) · "
  done; echo
done

while pgrep -f "^python3 train_field_cls.py" >/dev/null; do sleep 60; done
echo "[$(date +%H:%M:%S)] GPU 비어 있음 — 시작"

trained () {  # 학습은 끝났는데 평가가 없는 런(고아) 판정 — results.csv 행 수 = 헤더 + 에폭 수
  [ -f "$1/weights/last.pt" ] && [ -f "$1/results.csv" ] && [ "$(wc -l < "$1/results.csv")" -ge $((EP + 1)) ]
}
eval_ckpts () {  # eval_ckpts <out> <src> <res> [extra] — epochN.pt 곡선 (ultralytics 는 0부터 센 번호, 완료 에폭 = N+1)
  local out=$1 src=$2 res=$3; shift 3
  for w in "$out"/weights/epoch*.pt; do
    [ -f "$w" ] || continue
    n=$(basename "$w" .pt); n=${n#epoch}
    [ -f "$out/metrics_ep${n}.json" ] && continue
    python3 eval_field_cls.py --weights "$w" --src $src --imgsz "$res" --device 0 "$@" \
      --out "$out/metrics_ep${n}.json" --preds "$out/preds_ep${n}.csv" \
      || echo "[$(date +%H:%M:%S)] FAIL  $out eval ep$n"
  done
}
run_one () {  # run_one <out> <data> <eval_srcs> <res> [train/eval extra...]
  local out=$1 data=$2 srcs=$3 res=$4; shift 4
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; return; fi
  if trained "$out"; then
    echo "[$(date +%H:%M:%S)] 학습 완료본 재사용(평가만) $out"
  else
    echo "[$(date +%H:%M:%S)] start $out"
    python3 train_field_cls.py --model yolo11n-cls.pt --data "$data" --imgsz "$res" \
      --epochs "$EP" --seed "$SEED" --device 0 --workers 2 --out "$out" "$@" $EXTRA_TRAIN \
      || { echo "[$(date +%H:%M:%S)] FAIL  $out (train)"; return; }
  fi
  [ -n "$EXTRA_TRAIN" ] && eval_ckpts "$out" "$srcs" "$res" "$@"
  python3 eval_field_cls.py --weights "$out/weights/last.pt" --src $srcs \
    --imgsz "$res" --device 0 "$@" --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out (eval)"
}

# ── 열 1) str: 800(기준선 · 매 에폭 체크포인트 곡선, 30에폭 고정) ──
EXTRA_TRAIN="--save_period 1"
for SEED in $SEEDS; do run_one "runs_cls/v23456_11n_800str_s${SEED}" "$DS_STR" "$STR" 800; done
touch DONE_v23456_baseline
echo "== v23456 기준선(800 str × 3, 에폭 곡선 30점) 완료 $(date) =="
EXTRA_TRAIN=""

# ── 에폭 게이트: 팀장이 곡선을 보고 EPOCHS_v23456 에 에폭 수를 적을 때까지 대기 ──
until [ -s EPOCHS_v23456 ]; do sleep 60; done
EP=$(tr -dc '0-9' < EPOCHS_v23456)
[ "$EP" -ge 1 ] 2>/dev/null || { echo "EPOCHS_v23456 값이 이상함: '$(cat EPOCHS_v23456)'"; exit 1; }
[ "$EP" = "30" ] || SUF="_e${EP}"
echo "[$(date +%H:%M:%S)] 에폭 게이트 통과 — 나머지 24런 에폭 $EP (이름 접미사 '$SUF')"

for RES in 960 1120; do
  for SEED in $SEEDS; do run_one "runs_cls/v23456_11n_${RES}str${SUF}_s${SEED}" "$DS_STR" "$STR" "$RES"; done
done
touch DONE_v23456_res
echo "== 해상도 str 열 완료 $(date) =="

# ── 열 2·3) rectS · rectL × 해상도 3 ──
for RES in 800 960 1120; do
  W=$(python3 -c "print(int(round($RES*4/3)))")
  H=$(python3 -c "print(int(round($RES*3/4)))")
  for SEED in $SEEDS; do
    run_one "runs_cls/v23456_11n_${RES}rectS${SUF}_s${SEED}" "$DS_ORIG" "$ORIG" "$RES" --rect "$W" "$RES"
    run_one "runs_cls/v23456_11n_${RES}rectL${SUF}_s${SEED}" "$DS_ORIG" "$ORIG" "$RES" --rect "$RES" "$H"
  done
done
touch DONE_v23456_resasp
echo "== v23456 해상도×가로세로비 3×3 완료 $(date) — 다음 단계(버전×스케일)는 팀장 결정 =="
