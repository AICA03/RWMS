#!/bin/bash
# 3단계 태스크 비교 — 학습 큐.
#
# 한 단계가 실패해도 멈추지 않는다. 실패를 기록하고 다음으로 넘어간다
# (MODEL_COMPARISON 3-6). 사람이 개입하지 못하는 동안 도는 것을 전제로 한다.
#
# 실행: setsid nohup bash run_queue.sh > /data/runs/stage3/queue.log 2>&1 < /dev/null & disown

set -u
ROOT=/data/work/stage3
WORK=/data/runs/stage3
DATA=/data/intel_weld_full/raid/intel_robotic_welding_dataset
BOXING=/data/data/stage3/weld_1cls_v9
SPLIT=$ROOT/src/cls_head/splits/v2_661717_s42.json
STATUS=$WORK/queue_status.txt

mkdir -p "$WORK"
: > "$STATUS"

note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }

step() {  # step <이름> <명령...>
  local name="$1"; shift
  note "START $name"
  local t0=$(date +%s)
  if "$@" >> "$WORK/${name}.log" 2>&1; then
    note "OK    $name ($(( $(date +%s) - t0 ))초)"
  else
    note "FAIL  $name ($(( $(date +%s) - t0 ))초) — 로그 $WORK/${name}.log"
  fi
}

note "큐 시작 — GPU $(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader)"

# ── A 검출: 5조각 ───────────────────────────────────────────────
# 조각 0은 2에폭 스모크가 남아 있으므로 지운 뒤 처음부터 돌린다.
rm -rf "$WORK/runs/box_cv0"
step A-detect python3 "$ROOT/src/train_det.py" --mode box \
  --boxing-root "$BOXING" --work "$WORK" --weights-dir /data/work/weights \
  --epochs 250 --imgsz 640 --batch 8 --patience 40 --workers 4

# ── D 분류 헤드변경형: 시드 5개 ─────────────────────────────────
# C(exp-0013)와 조건을 맞춘다 — 10에폭 · batch 128 · 224 stretch · 증강 없음 · draft 없음.
cd "$ROOT/src/cls_head" || exit 1
step D-cls-head python3 run_seeds.py \
  --seeds 42,1337,2026,7,123 \
  --out-root "$WORK/cls_head_seeds" \
  --data-root "$DATA" --split-file "$SPLIT" \
  --epochs 10 --batch-size 128 --model-size s --workers 4

note "큐 끝"
note "결과 요약:"
grep -E "^\[.*\] (OK|FAIL)" "$STATUS" | tee -a "$STATUS"
