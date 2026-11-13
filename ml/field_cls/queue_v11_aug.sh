#!/usr/bin/env bash
# 11/13 팀장 지시 실험 세 갈래 — 21런. 기준 = 데이터셋 811 · 과볼록 ×6 · 트랙 B 의 기존 3런(v11_811_Boc6_26s_1120rectS_s*).
#   갈래 3 · 자르기 끔 : ds_v11_811oc6 + --nocrop (학습 중 무작위 자르기만 끈다)          × 시드 3 =  3런  Boc6nocrop
#   갈래 1 · 반복     : ds_v11_811oc6cb{2,4} (크랙·용락 ×2 · ×4 — 과볼록 ×6 은 그대로)    × 시드 3 =  6런  Boc6cb2 · Boc6cb4
#   갈래 2 · 변형본   : ds_v11_811ocaug{2,4,6,8} (과볼록 저장형 변형본 — 조명·음영·화질)   × 시드 3 = 12런  Bocaug2 · 4 · 6 · 8
# 갈래마다 기준에서 한 가지만 바꾼다. 26s · rectS 1120 · 30에폭 · 하이퍼파라미터 기본값 · workers 4(기준 런과 같게 —
# workers 를 바꾸면 증강 순서가 달라진다) · last.pt · 평가 = 811 검증 1,205장(dataset_v7c + dataset_v11add_811).
#
# 데이터셋은 발사 전에 만들어 둔다(이 큐는 있는지만 확인한다):
#   $PY make_ocrep_v8c.py --src ds_v11_811oc6 --targets crack burnthrough --tag cb --mults 2 4
#   $PY make_ocrep_v8c.py --src ds_v11_811 --tag ocaug --aug-dir ocaug_v11_811/images --mults 2 4 6 8
# 실행 순서 = 워크리스트의 위에서 아래. 미시작 런을 빼거나 순서를 바꾸려면 .v11aug_worklist 의 그 행만 고친다
# (가동 중인 이 스크립트 파일은 고치지 않는다). 완료 런(metrics.json 있음)은 건너뛴다 — 재시작 안전.
# 학습 시작은 한 번에 하나씩 150초 간격(GATE) — 새 ds 의 train.cache 를 두 런이 동시에 쓰지 않게 한다.
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v11_aug.sh > queue_v11_aug.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
LIST=.v11aug_worklist
LOCK=.v11aug_worklist.lock
GATE=.v11aug_start.lock

for d in ds_v11_811oc6 ds_v11_811oc6cb2 ds_v11_811oc6cb4 ds_v11_811ocaug2 ds_v11_811ocaug4 ds_v11_811ocaug6 ds_v11_811ocaug8; do
  [ -f "$d/multihot.csv" ] || { echo "데이터셋 없음: $d"; exit 1; }
done

echo "v11 증강 세 갈래 21런 가동 중 ($(date '+%F %T') 시작) — 끝나기 전에 서버를 끄지 마세요 (김대호)" > RUNNING_v11_aug_DO_NOT_STOP.txt
rm -f DONE_v11_aug FAIL_v11_aug

if [ ! -f "$LIST" ]; then  # 재시작이면 남은 행을 그대로 이어 간다
cat > "$LIST" << 'EOF'
ds_v11_811oc6 Boc6nocrop 42 --nocrop
ds_v11_811oc6 Boc6nocrop 1337 --nocrop
ds_v11_811oc6 Boc6nocrop 2026 --nocrop
ds_v11_811oc6cb2 Boc6cb2 42
ds_v11_811oc6cb2 Boc6cb2 1337
ds_v11_811oc6cb2 Boc6cb2 2026
ds_v11_811oc6cb4 Boc6cb4 42
ds_v11_811oc6cb4 Boc6cb4 1337
ds_v11_811oc6cb4 Boc6cb4 2026
ds_v11_811ocaug6 Bocaug6 42
ds_v11_811ocaug6 Bocaug6 1337
ds_v11_811ocaug6 Bocaug6 2026
ds_v11_811ocaug4 Bocaug4 42
ds_v11_811ocaug4 Bocaug4 1337
ds_v11_811ocaug4 Bocaug4 2026
ds_v11_811ocaug2 Bocaug2 42
ds_v11_811ocaug2 Bocaug2 1337
ds_v11_811ocaug2 Bocaug2 2026
ds_v11_811ocaug8 Bocaug8 42
ds_v11_811ocaug8 Bocaug8 1337
ds_v11_811ocaug8 Bocaug8 2026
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
           --src dataset_v7c dataset_v11add_811 --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 --multilabel \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK" "$GATE"
worker 0 >> lane_v11aug_gpu0.log 2>&1 &
worker 1 >> lane_v11aug_gpu1.log 2>&1 &
worker 2 >> lane_v11aug_gpu2.log 2>&1 &
worker 3 >> lane_v11aug_gpu3.log 2>&1 &
wait
grep -h -E " done  | FAIL  " lane_v11aug_gpu*.log | sort
n_ok=$(ls runs_cls/v11_811_Boc6nocrop_26s_1120rectS_s*/metrics.json runs_cls/v11_811_Boc6cb[24]_26s_1120rectS_s*/metrics.json \
          runs_cls/v11_811_Bocaug[2468]_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if grep -q " FAIL  " lane_v11aug_gpu*.log; then touch FAIL_v11_aug; else touch DONE_v11_aug; fi
rm -f RUNNING_v11_aug_DO_NOT_STOP.txt
echo "== v11 증강 세 갈래 완료 $(date) — metrics $n_ok개 =="
