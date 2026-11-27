#!/usr/bin/env bash
# ⑦ 가로세로비 4-arm (10/28 팀장 확정) — 같은 데이터·시드·짧은변 해상도에서 입력 표현만 바꾼다.
#
#   arm  | 끝단        | 형상   | 런 이름 tag
#   crop | 좌우 25% 손실 | 보존   | ${RES}        (해상도 스캔 런 재사용 가능)
#   pad  | 보존        | 보존   | ${RES}pad     (dataset_v234pad = 114 회색 정사각 패딩 사본)
#   str  | 보존        | 왜곡   | ${RES}str     (dataset_v234str = 정사각 왜곡 사본)
#   rectS| 보존        | 보존   | ${RES}rectS   (4/3·RES × RES — 짧은 변 기준, 예 800→1067×800)
#   rectL| 보존        | 보존   | ${RES}rectL   (RES × 3/4·RES — 긴 변 기준, 예 800→800×600)
#   ※ 직사각 両사이즈는 10/27 팀장 추가 지시. 크롭 2,787/2,791장이 정확히 4:3(10/28 실측).
#
# 사용법 (파드):
#   RES=800 SET= setsid nohup bash /data/field_cls/queue_aspect.sh > /data/field_cls/queue_asp.log 2>&1 < /dev/null &
#   RES=800 SET=bal50 ...   # 비율 게이트에서 균형셋이 선택된 경우
#
# SET="" 면 전체 v234(정상 83.2%), SET=balNN 이면 그 비율 균형셋을 쓴다.
# 균형셋의 pad/str 변형은 make_balance_sets.py --img-root 로 "같은 파일 선택, 다른 픽셀"로 만든다.
# 런당 실측(2,381장·30에폭·평가 포함): 800 ~65분 · 640 ~56분 · 480 ~49분. 균형셋은 장수 비례.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

RES=${RES:?짧은 변 해상도를 RES= 로 지정 (예: RES=800)}
SET=${SET-}
SEEDS=${SEEDS:-"42 1337 2026"}
ORIG_SRCS="/data/field_cls/dataset_v2 /data/field_cls/dataset_v3 /data/field_cls/dataset_v4"
RECT_W=$(python3 -c "print(int(round($RES*4/3)))")
RECT_H=$(python3 -c "print(int(round($RES*3/4)))")

if [ -z "$SET" ]; then
  PREFIX=v234; DS_ORIG=ds_v234; DS_PAD=ds_v234pad; DS_STR=ds_v234str
  PAD_SRCS=/data/field_cls/dataset_v234pad; STR_SRCS=/data/field_cls/dataset_v234str
  [ -d "$DS_PAD" ] || python3 build_cls_dataset.py --src /data/field_cls/dataset_v234pad --out "$DS_PAD" || exit 1
  [ -d "$DS_STR" ] || python3 build_cls_dataset.py --src /data/field_cls/dataset_v234str --out "$DS_STR" || exit 1
else
  LVL=${SET#bal}
  PREFIX=v234${SET}; DS_ORIG=ds_v234${SET}; DS_PAD=ds_v234padbal${LVL}; DS_STR=ds_v234strbal${LVL}
  PAD_SRCS=/data/field_cls/dataset_v234pad; STR_SRCS=/data/field_cls/dataset_v234str
  [ -d "$DS_ORIG" ] || python3 make_balance_sets.py || exit 1
  [ -d "$DS_PAD" ] || python3 make_balance_sets.py --img-root dataset_v234pad \
      --out-prefix ds_v234padbal --list-prefix balance_pad_ || exit 1
  [ -d "$DS_STR" ] || python3 make_balance_sets.py --img-root dataset_v234str \
      --out-prefix ds_v234strbal --list-prefix balance_str_ || exit 1
  # 같은 파일이 뽑혔는지 대조 (선택이 사본 루트에 의존하지 않음을 매 실행 확인)
  for p in pad str; do
    if ! cmp -s "balance_train_${LVL}.csv" "balance_${p}_${LVL}.csv"; then
      echo "선택 불일치: balance_train_${LVL}.csv != balance_${p}_${LVL}.csv — 중단"; exit 1
    fi
  done
fi

for d in runs_cls/${PREFIX}_11n_${RES}*/; do
  [ -d "$d" ] || continue
  [ -f "${d}metrics.json" ] || { echo "partial 제거 $d"; rm -rf "$d"; }
done

run_arm() {  # run_arm <tag> <data> <eval_srcs> <train_extra...>
  local tag=$1 data=$2 srcs=$3; shift 3
  for seed in $SEEDS; do
    local out="runs_cls/${PREFIX}_11n_${tag}_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%H:%M:%S)] start $out"
    python3 train_field_cls.py --model yolo11n-cls.pt --data "$data" --imgsz "$RES" \
      --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" "$@" \
      && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src $srcs \
           --imgsz "$RES" --device 0 "$@" \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
  done
}

run_arm "$RES"      "$DS_ORIG" "$ORIG_SRCS"                                   # crop (기준 arm)
run_arm "${RES}pad" "$DS_PAD"  "$PAD_SRCS"
run_arm "${RES}str" "$DS_STR"  "$STR_SRCS"
run_arm "${RES}rectS" "$DS_ORIG" "$ORIG_SRCS" --rect "$RECT_W" "$RES"
run_arm "${RES}rectL" "$DS_ORIG" "$ORIG_SRCS" --rect "$RES" "$RECT_H"

touch "DONE_aspect_${PREFIX}_${RES}"
echo "== 가로세로비 4-arm 완료 $(date) =="
