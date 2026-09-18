#!/bin/bash
# 3단계 2단계 큐 — 1단계 큐(A 검출 · D 분류)가 끝나면 이어서 돈다.
#
# 순서를 이렇게 잡은 이유: 세그(B)가 가장 오래 걸리므로, 먼저 A·C·D 를 채점해
# 결과를 일찍 볼 수 있게 하고 세그는 뒤로 미룬다. 세그가 끝나면 전체를 다시 채점한다.
#
# 실행: setsid nohup bash run_phase2.sh > /data/runs/stage3/phase2.log 2>&1 < /dev/null & disown

set -u
ROOT=/data/work/stage3
WORK=/data/runs/stage3
BOXING=/data/data/stage3/weld_1cls_v9
IMGS=$BOXING/images/train
INDEX=$ROOT/data/boxing_index.json
GRID=/data/runs/fp_output
STATUS=$WORK/queue_status.txt
SEEDS="42 1337 2026 7 123"

note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() {
  local name="$1"; shift
  note "START $name"
  local t0=$(date +%s)
  if "$@" >> "$WORK/${name}.log" 2>&1; then note "OK    $name ($(( $(date +%s) - t0 ))초)"
  else note "FAIL  $name ($(( $(date +%s) - t0 ))초) — 로그 $WORK/${name}.log"; fi
}

# ── 1단계 큐가 끝날 때까지 기다린다 ────────────────────────────
note "PHASE2 대기 — 1단계 큐 종료를 기다린다"
while pgrep -f "run_queue.sh" > /dev/null; do sleep 60; done
note "PHASE2 시작"

# ── 분류 예측 덤프: C(격자 재사용) · D(신규 학습) ──────────────
dump() {  # dump <태그> <종류> <가중치>
  [ -f "$3" ] || { note "SKIP  dump $1 — 가중치 없음 $3"; return; }
  python3 "$ROOT/src/dump_cls_preds.py" --kind "$2" --weights "$3" \
    --index "$INDEX" --image-root "$IMGS" --tag "$1" \
    --out "$WORK/preds_cls/$1.json" >> "$WORK/dump_cls.log" 2>&1 \
    && note "OK    dump $1" || note "FAIL  dump $1"
}
note "START dump-cls"
for s in $SEEDS; do dump "C-seed$s" ultralytics "$GRID/exp-0013/seed$s/weights/best.pt"; done
for s in $SEEDS; do dump "D-seed$s" head "$WORK/cls_head_seeds/seed$s/best.pt"; done
# 참고선 — 격자 최고(v26-x)와 1단계 채택본(v11-m). 판정에는 쓰지 않는다.
for s in $SEEDS; do dump "ref-v26x-seed$s" ultralytics "$GRID/exp-0027/seed$s/weights/best.pt"; done
for s in $SEEDS; do dump "ref-v11m-seed$s" ultralytics "$GRID/exp-0014/seed$s/weights/best.pt"; done
note "OK    dump-cls"

# ── A·C·D 채점과 시각화 (세그 전에 먼저 본다) ──────────────────
step score-axis3-box python3 "$ROOT/src/score_axis3.py" --predictions "$WORK/predictions" \
  --boxing-root "$BOXING" --mode box --out "$WORK/scores/axis3_box.json"

step score-axis1-nodseg python3 "$ROOT/src/score_axis1.py" --index "$INDEX" \
  --det "A-detect:$WORK/predictions:box" \
  --cls "C-base:$WORK/preds_cls/C-seed*.json" \
  --cls "D-head:$WORK/preds_cls/D-seed*.json" \
  --cls "ref-v26x:$WORK/preds_cls/ref-v26x-seed*.json" \
  --cls "ref-v11m:$WORK/preds_cls/ref-v11m-seed*.json" \
  --out "$WORK/scores/axis1_partial.json"

step viz-box python3 "$ROOT/src/viz.py" --predictions "$WORK/predictions" \
  --boxing-root "$BOXING" --mode box --out "$WORK/viz"

# ── B 세그: 5조각 ──────────────────────────────────────────────
if [ -d "$BOXING/labels_seg/train" ]; then
  step B-seg python3 "$ROOT/src/train_det.py" --mode seg \
    --boxing-root "$BOXING" --work "$WORK" --weights-dir /data/work/weights \
    --epochs 250 --imgsz 640 --batch 8 --patience 40 --workers 4
else
  note "SKIP  B-seg — 마스크 라벨이 없다"
fi

# ── 세그 포함 최종 채점 ────────────────────────────────────────
step score-axis3-seg python3 "$ROOT/src/score_axis3.py" --predictions "$WORK/predictions" \
  --boxing-root "$BOXING" --mode seg --out "$WORK/scores/axis3_seg.json"

step score-axis1-final python3 "$ROOT/src/score_axis1.py" --index "$INDEX" \
  --det "A-detect:$WORK/predictions:box" \
  --det "B-seg:$WORK/predictions:seg" \
  --cls "C-base:$WORK/preds_cls/C-seed*.json" \
  --cls "D-head:$WORK/preds_cls/D-seed*.json" \
  --cls "ref-v26x:$WORK/preds_cls/ref-v26x-seed*.json" \
  --cls "ref-v11m:$WORK/preds_cls/ref-v11m-seed*.json" \
  --out "$WORK/scores/axis1.json"

step viz-seg python3 "$ROOT/src/viz.py" --predictions "$WORK/predictions" \
  --boxing-root "$BOXING" --mode seg --out "$WORK/viz"

note "PHASE2 끝"
