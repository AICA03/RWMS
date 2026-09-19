#!/bin/bash
# 3단계 재실험 — C 와 D 를 둘 다 30에폭으로.
#
# 1차 실험은 C(exp-0013)가 10에폭이라 D 도 10에폭으로 맞췄는데, D 가 그 안에서
# 수렴하지 않았다. 에폭 수를 맞춘 것이지 수렴 상태를 맞춘 것이 아니었다.
# 이번에는 둘 다 30에폭으로 올려 같은 조건에서 다시 비교한다.
#
# 실행: setsid nohup bash run_rerun30.sh > /data/runs/stage3/rerun30.log 2>&1 < /dev/null & disown

set -u
ROOT=/data/work/stage3
PIPE=/data/fp_output
WORK=/data/runs/stage3
DATA=/data/intel_weld_full/raid/intel_robotic_welding_dataset
SPLIT=$ROOT/src/cls_head/splits/v2_661717_s42.json
INDEX=$ROOT/data/boxing_index.json
IMGS=/data/data/stage3/weld_1cls_v9/images/train
STATUS=$WORK/rerun30_status.txt
SEEDS="42 1337 2026 7 123"

# 우리 파이프라인 config 가 ${WELD_DATA_ROOT} 를 치환한다 — 없으면 시작도 못 한다
export WELD_DATA_ROOT=$DATA

: > "$STATUS"
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() {
  local name="$1"; shift
  note "START $name"
  local t0=$(date +%s)
  if "$@" >> "$WORK/rerun_${name}.log" 2>&1; then note "OK    $name ($(( $(date +%s) - t0 ))초)"
  else note "FAIL  $name ($(( $(date +%s) - t0 ))초)"; fi
}

note "재실험 시작 — C·D 둘 다 30에폭"

# ── C 기본형 30에폭 ────────────────────────────────────────────
cp "$ROOT/configs/exp-s3c30.yaml" "$PIPE/experiments/configs/exp-s3c30.yaml"
cd "$PIPE" || exit 1
step C30-train python3 src/train_cls.py --config experiments/configs/exp-s3c30.yaml
step C30-eval  python3 src/evaluate_cls.py --config experiments/configs/exp-s3c30.yaml

# ── D 헤드변경형 30에폭 ────────────────────────────────────────
cd "$ROOT/src/cls_head" || exit 1
step D30-train python3 run_seeds.py --seeds 42,1337,2026,7,123 \
  --out-root "$WORK/cls_head_seeds_30" --data-root "$DATA" --split-file "$SPLIT" \
  --epochs 30 --batch-size 128 --model-size s --workers 4
step D30-eval  python3 eval_seed_report.py --seeds-root "$WORK/cls_head_seeds_30" \
  --split-file "$SPLIT" --data-root "$DATA"

# ── 축 1 덤프와 채점 (30에폭 조건) ─────────────────────────────
cd "$ROOT" || exit 1
note "START dump30"
for s in $SEEDS; do
  for spec in "C30-seed$s:ultralytics:/data/runs/fp_output/exp-s3c30/seed$s/weights/best.pt" \
              "D30-seed$s:head:$WORK/cls_head_seeds_30/seed$s/best.pt"; do
    IFS=: read -r tag kind w <<< "$spec"
    [ -f "$w" ] || { note "SKIP  dump $tag"; continue; }
    python3 src/dump_cls_preds.py --kind "$kind" --weights "$w" --index "$INDEX" \
      --image-root "$IMGS" --tag "$tag" --out "$WORK/preds_cls/$tag.json" \
      >> "$WORK/rerun_dump.log" 2>&1 && note "OK    dump $tag" || note "FAIL  dump $tag"
  done
done
note "OK    dump30"

step score-axis1-30 python3 src/score_axis1.py --index "$INDEX" \
  --det "A-detect:$WORK/predictions:box" --det "B-seg:$WORK/predictions:seg" \
  --cls "C10-base:$WORK/preds_cls/C-seed*.json" \
  --cls "D10-head:$WORK/preds_cls/D-seed*.json" \
  --cls "C30-base:$WORK/preds_cls/C30-seed*.json" \
  --cls "D30-head:$WORK/preds_cls/D30-seed*.json" \
  --out "$WORK/scores/axis1_30ep.json"

note "재실험 끝"
grep -E "^\[.*\] (OK|FAIL|SKIP)" "$STATUS" | tail -30
