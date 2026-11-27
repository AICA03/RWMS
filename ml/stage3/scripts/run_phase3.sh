#!/bin/bash
# 3단계 3단계 큐 — 2단계 큐가 끝나면 이어서 돈다.
#   축 2 (분류 10종) 전체 val 평가 · 축 4 비용 측정 · 최종 보고서
#
# 비용 측정을 마지막에 두는 이유: 학습이 도는 동안 CPU 4코어를 나눠 쓰면
# CPU 지연이 부풀려진다. 아무것도 안 도는 상태에서 재야 값이 쓸모 있다.
#
# 실행: setsid nohup bash run_phase3.sh > /data/runs/stage3/phase3.log 2>&1 < /dev/null & disown

set -u
ROOT=/data/work/stage3
WORK=/data/runs/stage3
BOXING=/data/data/stage3/weld_1cls_v9
SPLIT=$ROOT/src/cls_head/splits/v2_661717_s42.json
DATA=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/queue_status.txt

note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() {
  local name="$1"; shift
  note "START $name"
  local t0=$(date +%s)
  if "$@" >> "$WORK/${name}.log" 2>&1; then note "OK    $name ($(( $(date +%s) - t0 ))초)"
  else note "FAIL  $name ($(( $(date +%s) - t0 ))초) — 로그 $WORK/${name}.log"; fi
}

note "PHASE3 대기 — 2단계 큐 종료를 기다린다"
while pgrep -f "run_phase2.sh" > /dev/null; do sleep 60; done
note "PHASE3 시작"

# ── 축 2: D 의 전체 val 클래스별 지표 (재학습 없음) ─────────────
if [ -d "$WORK/cls_head_seeds" ]; then
  cd "$ROOT/src/cls_head" || exit 1
  step axis2-D python3 eval_seed_report.py --seeds-root "$WORK/cls_head_seeds" \
    --split-file "$SPLIT" --data-root "$DATA"
else
  note "SKIP  axis2-D — 학습 결과가 없다"
fi

# ── 축 4: 비용 (아무것도 안 도는 상태에서) ──────────────────────
cd "$ROOT" || exit 1
SAMPLE=$(ls "$BOXING/images/train"/*.jpg | head -1)
step cost python3 src/score_cost.py --sample "$SAMPLE" --out "$WORK/scores/cost.json" \
  --entry "A-detect:yolo:$WORK/runs/box_cv0/weights/best.pt:640" \
  --entry "B-seg:yolo:$WORK/runs/seg_cv0/weights/best.pt:640" \
  --entry "C-base:yolo:/data/runs/fp_output/exp-0013/seed42/weights/best.pt:224" \
  --entry "D-head:head:$WORK/cls_head_seeds/seed42/best.pt:224"

# ── 최종 보고서 ────────────────────────────────────────────────
step report python3 src/report.py --work "$WORK" --index "$ROOT/data/boxing_index.json" \
  --grid /data/runs/fp_output --out "$WORK/report.md"

note "PHASE3 끝 — 전체 완료"
note "요약:"
grep -E "^\[.*\] (OK|FAIL|SKIP)" "$STATUS" | tail -30 | tee -a "$STATUS"
