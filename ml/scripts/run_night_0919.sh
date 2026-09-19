#!/bin/bash
# 2026-09-19 밤 큐 — 3단계·다중박스가 끝나 GPU가 비었을 때 돌린다.
#
# 무엇을 왜 하는가
#   1) 4단계 회귀 검증 — imgsz를 [h, w]로 넓힌 변경이 기존 정사각 경로를 건드렸는지.
#      변환 동치는 로컬에서 텐서로 확인했고, 여기서는 ultralytics 쪽을 본다.
#      실패하면 4단계 본 실험을 시작하면 안 된다. 2·3과는 독립이라 큐는 계속 간다.
#   2) last.pt 일괄 평가 — ultralytics는 정확도로 best.pt를 고르는데 우리는 mAP로
#      순위를 매긴다(상관 0.708). 같은 실행의 last.pt를 mAP로 재면 1·2단계의
#      비단조 순위가 체크포인트 선택 탓인지 갈린다. 학습 0회.
#   3) 분할 σ 재측정 — 지금 쓰는 σ 0.0275는 yolo11n·10에폭에서 잰 값이다.
#      C30 조건(yolo11s·30에폭)에서 학습 시드를 42로 고정하고 분할만 바꿔 다시 잰다.
#      C30의 seed42가 s42 표본이므로 여기 4개를 더해 표본 5개가 된다.
#
# 큐는 실패해도 멈추지 않는다. 기록하고 다음으로 넘어간다.
set -u
PIPE=/data/fp_output
WORK=/data/runs/stage3
DATA=/data/intel_weld_full/raid/intel_robotic_welding_dataset
export WELD_DATA_ROOT=$DATA
STATUS=$WORK/night0919_status.txt
: > "$STATUS"

note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/night_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

cd "$PIPE" || exit 1
note "밤 큐 시작 — GPU 여유 $(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader)"

# ---- 1) 4단계 회귀 검증 -------------------------------------------------
note "[1/3] 4단계 회귀 검증"
step regress-train python3 src/train_cls.py --config experiments/configs/probe-imgsz-regress.yaml
step regress-eval  python3 src/evaluate_cls.py --config experiments/configs/probe-imgsz-regress.yaml
step regress-cmp   python3 scripts/compare_regress.py \
  --base /data/runs/fp_output/exp-0013/seed42/metrics.json \
  --new  /data/runs/fp_output/probe-imgsz-regress/seed42/metrics.json

# ---- 2) last.pt 일괄 평가 -----------------------------------------------
note "[2/3] last.pt 일괄 평가"
n_ok=0; n_fail=0; n_skip=0
for run in /data/runs/fp_output/*/; do
  exp=$(basename "$run")
  cfg="$PIPE/experiments/configs/$exp.yaml"
  [ -f "$cfg" ] || { note "SKIP  last.pt $exp (config 없음)"; n_skip=$((n_skip+1)); continue; }
  for sd in "$run"seed*/; do
    [ -d "$sd" ] || continue
    s=$(basename "$sd"); s=${s#seed}
    [ -f "$sd/weights/last.pt" ] || { n_skip=$((n_skip+1)); continue; }
    if python3 src/evaluate_cls.py --config "$cfg" --seed "$s" --checkpoint last \
         >> "$WORK/night_lastpt.log" 2>&1; then n_ok=$((n_ok+1))
    else n_fail=$((n_fail+1)); note "FAIL  last.pt $exp/seed$s"; fi
  done
done
note "last.pt 평가 끝 — OK $n_ok · FAIL $n_fail · SKIP $n_skip"

# ---- 3) 분할 σ 재측정 ---------------------------------------------------
note "[3/3] 분할 σ 재측정 (4회)"
for n in 1 2 3 4; do
  cfg=experiments/configs/sigma-s$n.yaml
  # s1·s2는 분할 파일이 이미 있다. split.py는 덮어쓰지 않고 거부하므로 건너뛴다.
  if [ ! -f "$PIPE/splits/v2_661717_s$n.json" ]; then
    step "sigma-s$n-split" python3 src/split.py --config "$cfg"
  else
    note "SKIP  sigma-s$n-split (분할 파일이 이미 있다)"
  fi
  step "sigma-s$n-prepare" python3 src/prepare_cls.py --config "$cfg"
  step "sigma-s$n-train"   python3 src/train_cls.py   --config "$cfg"
  step "sigma-s$n-eval"    python3 src/evaluate_cls.py --config "$cfg"
done

note "밤 큐 끝"
grep -E "^\[.*\] (OK|FAIL)" "$STATUS" | tail -40
