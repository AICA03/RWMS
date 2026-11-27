#!/usr/bin/env bash
# 11/18 팀장 지시 — 대조군 3런: 데이터셋 811 · 자르기 끔 · 과볼록을 늘리지 않음(반복 · 변형본 없음) · 트랙 B.
#   ds_v11_811 + --nocrop × 시드 42 · 1337 · 2026 = 3런  Boc1nocrop
# 자르기 끔 묶음의 과볼록 증강 조건들(Boc{2,4,6,8}nocrop · Bocaug{2,4,6,8}nocrop)과 견줄 "×1" 이고, 멘토 제안 실험
# (손실 가중치 등)의 기준이다. 조건은 queue_v11_aug.sh 와 같다 — 26s · rectS 1120 · 30에폭 · 하이퍼파라미터 기본값 ·
# workers 4(바꾸면 증강 순서가 달라진다) · last.pt.
# 평가 = 811 검증 1,205장 · **재검 정정 라벨 811c**(dataset_v7cc + dataset_v11add_811c — 11/18 부터의 채점 라벨).
# 실행 순서 = 워크리스트의 위에서 아래. 완료 런(metrics.json 있음)은 건너뛴다 — 재시작 안전.
# 학습 시작은 한 번에 하나씩 150초 간격(GATE) — train.cache 를 두 런이 동시에 쓰지 않게 한다.
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v11_ctrl.sh > queue_v11_ctrl.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
LIST=.v11ctrl_worklist
LOCK=.v11ctrl_worklist.lock
GATE=.v11ctrl_start.lock

[ -f ds_v11_811/multihot.csv ] || { echo "데이터셋 없음: ds_v11_811"; exit 1; }
for r in dataset_v7cc dataset_v11add_811c; do
  [ -f "$r/val_manifest.csv" ] && [ -d "$r/val/images" ] || { echo "평가 루트 없음: $r"; exit 1; }
done

echo "v11 대조군 3런 가동 중 ($(date '+%F %T') 시작) — 끝나기 전에 서버를 끄지 마세요 (김대호)" > RUNNING_v11_ctrl_DO_NOT_STOP.txt
rm -f DONE_v11_ctrl FAIL_v11_ctrl

if [ ! -f "$LIST" ]; then  # 재시작이면 남은 행을 그대로 이어 간다
cat > "$LIST" << 'EOF'
ds_v11_811 Boc1nocrop 42 --nocrop
ds_v11_811 Boc1nocrop 1337 --nocrop
ds_v11_811 Boc1nocrop 2026 --nocrop
EOF
fi

pop() {  # 작업 하나 원자적으로 꺼내기 (빈 목록이면 빈 문자열)
  flock "$LOCK" bash -c "head -n 1 '$LIST'; sed -i '1d' '$LIST'"
}

worker() {  # $1 = GPU
  g=$1
  while :; do
    job=$(pop)
    [ -z "$job" ] && break
    set -- $job
    ds=$1; tag=$2; seed=$3; shift 3; extra="$*"
    out="runs_cls/v11_811_${tag}_26s_1120rectS_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    flock "$GATE" sleep 150  # 학습 시작 간격
    echo "[$(date +%F' '%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY train_field_cls.py --model yolo26s-cls.pt \
        --data "$ds" --imgsz 1120 --rect 1493 1120 --multilabel $extra \
        --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src dataset_v7cc dataset_v11add_811c --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 --multilabel \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK" "$GATE"
worker 0 >> lane_v11ctrl_gpu0.log 2>&1 &
worker 1 >> lane_v11ctrl_gpu1.log 2>&1 &
worker 2 >> lane_v11ctrl_gpu2.log 2>&1 &
worker 3 >> lane_v11ctrl_gpu3.log 2>&1 &
wait
grep -h -E " done  | FAIL  " lane_v11ctrl_gpu*.log | sort
n_ok=$(ls runs_cls/v11_811_Boc1nocrop_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if grep -q " FAIL  " lane_v11ctrl_gpu*.log; then touch FAIL_v11_ctrl; else touch DONE_v11_ctrl; fi
rm -f RUNNING_v11_ctrl_DO_NOT_STOP.txt
echo "== v11 대조군 완료 $(date) — metrics $n_ok개 =="
