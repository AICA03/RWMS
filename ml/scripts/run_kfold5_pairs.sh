#!/bin/bash
# 5-fold 짝 비교 두 건 — 기준선은 이미 돌아간 kfold5-f* (yolo11s · 224 stretch) 다.
#
# ① kfold5m   — 모델 크기 s -> m.  "모델 순위가 분할에 따라 뒤집히나"를 잰다.
#    s↔m 은 단일 분할에서 0.0173 으로 채택선 0.015 바로 위다. 가장 예민한 지점이라 골랐다.
# ② kfold5nat — 입력 224 정사각 stretch -> 352x160 native. 같은 픽셀 예산에서 왜곡만 없앤다.
#    변형(Warping)이 전역 기하 결함인데 가로를 2.22배 압축해 넣고 있다는 가설을 직접 시험한다.
#    혼동 분석에서 변형은 특정 클래스와 헷갈리는 게 아니라 12.8%를 "정상"으로 부른다.
#
# 둘 다 같은 5조각을 쓰므로 조각 난이도가 상쇄된다(짝 비교). 조각별 차이의 부호를 본다.
set -u
PIPE=/data/fp_output; WORK=/data/runs/stage3
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/kfold_pairs_status.txt
: > "$STATUS"
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/pair_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

cd "$PIPE" || exit 1
note "짝 비교 시작 — GPU $(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader)"
for tag in m nat; do
  for k in 0 1 2 3 4; do
    cfg=experiments/configs/kfold5$tag-f$k.yaml
    step "$tag-f$k-prepare" python3 src/prepare_cls.py  --config "$cfg"
    step "$tag-f$k-train"   python3 src/train_cls.py    --config "$cfg"
    step "$tag-f$k-eval"    python3 src/evaluate_cls.py --config "$cfg"
  done
  note "$tag 5조각 완료"
done
note "짝 비교 끝"
grep -E "^\[.*\] (OK|FAIL)" "$STATUS" | tail -40
