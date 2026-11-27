#!/usr/bin/env bash
# 11/18 팀장 지시(「신규구조」 세션) — 구조 비교 1단계: 무작위 지우기 켬 대 끔 6런.
#   둘 다 자리 옮기는 변환 5종(좌우·상하 이동 · 회전 · 기울이기 2)은 끈다(--nomove — 팀장 "비드가 잘리면 끈다").
#   ds_v11_811oc6 + --nocrop --nomove            × 시드 42 · 1337 · 2026 = 3런  Boc6nomv    (지우기 켬)
#   ds_v11_811oc6 + --nocrop --nomove --noerase  × 시드 42 · 1337 · 2026 = 3런  Boc6nomvne  (지우기 끔)
# 견줄 기존 런 = Boc6nocrop(자르기 끔 · 이동 켬 · 지우기 켬 — 같은 데이터 · 같은 시드).
# 그 밖의 조건은 queue_v11_aug.sh · queue_v11_ctrl.sh 와 같다 — 26s · rectS 1120 · 30에폭 · 하이퍼파라미터 기본값 ·
# 배치 16(기본값) · workers 4 · last.pt. 평가 = 811 검증 1,205장 · 재검 정정 라벨 811c.
# 레인은 gpu0~2 세 개만 쓴다(6런이라 네 개를 써도 끝나는 시각이 같다 — gpu3 은 비워 둔다).
# 실행 순서 = 워크리스트의 위에서 아래. 완료 런(metrics.json 있음)은 건너뛴다 — 재시작 안전.
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v11_struct1.sh > queue_v11_struct1.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
LIST=.v11struct1_worklist
LOCK=.v11struct1_worklist.lock
GATE=.v11struct1_start.lock

[ -f ds_v11_811oc6/multihot.csv ] || { echo "데이터셋 없음: ds_v11_811oc6"; exit 1; }
for r in dataset_v7cc dataset_v11add_811c; do
  [ -f "$r/val_manifest.csv" ] && [ -d "$r/val/images" ] || { echo "평가 루트 없음: $r"; exit 1; }
done
grep -q -- "--nomove" train_field_cls.py || { echo "train_field_cls.py 에 --nomove 가 없다 — 최신본을 올릴 것"; exit 1; }

echo "v11 구조 비교 1단계 6런 가동 중 ($(date '+%F %T') 시작 · gpu0~2) — 끝나기 전에 서버를 끄지 마세요 (김대호 · 신규구조 세션)" > RUNNING_v11_struct1_DO_NOT_STOP.txt
rm -f DONE_v11_struct1 FAIL_v11_struct1

if [ ! -f "$LIST" ]; then  # 재시작이면 남은 행을 그대로 이어 간다
cat > "$LIST" << 'EOF'
ds_v11_811oc6 Boc6nomv 42 --nocrop --nomove
ds_v11_811oc6 Boc6nomvne 42 --nocrop --nomove --noerase
ds_v11_811oc6 Boc6nomv 1337 --nocrop --nomove
ds_v11_811oc6 Boc6nomvne 1337 --nocrop --nomove --noerase
ds_v11_811oc6 Boc6nomv 2026 --nocrop --nomove
ds_v11_811oc6 Boc6nomvne 2026 --nocrop --nomove --noerase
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
    flock "$GATE" sleep 150  # 학습 시작 간격 — train.cache 를 두 런이 동시에 쓰지 않게 한다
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
worker 0 >> lane_v11struct1_gpu0.log 2>&1 &
worker 1 >> lane_v11struct1_gpu1.log 2>&1 &
worker 2 >> lane_v11struct1_gpu2.log 2>&1 &
wait
grep -h -E " done  | FAIL  " lane_v11struct1_gpu*.log | sort
n_ok=$(ls runs_cls/v11_811_Boc6nomv*_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if grep -q " FAIL  " lane_v11struct1_gpu*.log; then touch FAIL_v11_struct1; else touch DONE_v11_struct1; fi
rm -f RUNNING_v11_struct1_DO_NOT_STOP.txt
echo "== v11 구조 비교 1단계 완료 $(date) — metrics $n_ok개 =="
