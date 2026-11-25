#!/usr/bin/env bash
# 11/25 팀장 지시 앞 차수 제거 실험 — 학습 2-11 · 3-11 · 4-11 · 5-11차(ds_v12abl_r{2,3,4,5}ocaug2 · 자르기 끔 · 과볼록 변형본 ×2) × 시드 3 = 12런.
# 평가 = 그룹핑된 12차 검증 1,620장(abl12_val12 · 324부품) — 811c 수치와 직접 비교하지 않는다. 대조 조건 없음(11-23 팀장).
# 행 = ds 태그 시드 imgsz rectW rectH batch 추가인자… · 런 이름 runs_cls/v12_val12_<태그>_26s_<imgsz>rectS_s<시드> · 긴 런부터(4레인)
# 레인(GPU) g 는 GPU 에 프로세스가 없고 메모리 1,000MiB 미만인 상태가 60초 간격 2회 연속일 때만 일을 꺼낸다. 남의 런은 건드리지 않는다.
# 나머지 조건은 queue_v11_p12.sh 와 같다(26s · 30에폭 · 기본 하이퍼파라미터 · workers 4 · last.pt · 학습 시작 간격 150초 · 완료 런(metrics.json)은 건너뛴다).
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v12_abl.sh > queue_v12_abl.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
LIST=.v12abl_worklist
LOCK=.v12abl_worklist.lock
GATE=.v12abl_start.lock
PICK=.gpu_pick.lock

for r in 2 3 4 5; do [ -f ds_v12abl_r${r}ocaug2/multihot.csv ] || { echo "데이터셋 없음: ds_v12abl_r${r}ocaug2"; exit 1; }; done
for r in abl12_val12; do
  [ -f "$r/val_manifest.csv" ] && [ -d "$r/val/images" ] || { echo "평가 루트 없음: $r"; exit 1; }
done

echo "앞 차수 제거 12런(2-11 · 3-11 · 4-11 · 5-11차 × 시드 3 · 검증 12차) 가동 중 ($(date '+%F %T') 큐 시작) — 끝나기 전에 서버를 끄지 마세요 (김대호 · 분류 세션)" > RUNNING_v12_abl_DO_NOT_STOP.txt
rm -f DONE_v12_abl FAIL_v12_abl

if [ ! -f "$LIST" ]; then  # 재시작이면 남은 행을 그대로 이어 간다
cat > "$LIST" << 'EOF'
ds_v12abl_r2ocaug2 r2Bocaug2nocrop 42 1120 1493 1120 16 --nocrop
ds_v12abl_r2ocaug2 r2Bocaug2nocrop 1337 1120 1493 1120 16 --nocrop
ds_v12abl_r2ocaug2 r2Bocaug2nocrop 2026 1120 1493 1120 16 --nocrop
ds_v12abl_r3ocaug2 r3Bocaug2nocrop 42 1120 1493 1120 16 --nocrop
ds_v12abl_r3ocaug2 r3Bocaug2nocrop 1337 1120 1493 1120 16 --nocrop
ds_v12abl_r3ocaug2 r3Bocaug2nocrop 2026 1120 1493 1120 16 --nocrop
ds_v12abl_r4ocaug2 r4Bocaug2nocrop 42 1120 1493 1120 16 --nocrop
ds_v12abl_r4ocaug2 r4Bocaug2nocrop 1337 1120 1493 1120 16 --nocrop
ds_v12abl_r4ocaug2 r4Bocaug2nocrop 2026 1120 1493 1120 16 --nocrop
ds_v12abl_r5ocaug2 r5Bocaug2nocrop 42 1120 1493 1120 16 --nocrop
ds_v12abl_r5ocaug2 r5Bocaug2nocrop 1337 1120 1493 1120 16 --nocrop
ds_v12abl_r5ocaug2 r5Bocaug2nocrop 2026 1120 1493 1120 16 --nocrop
EOF
fi

lane_free() {  # $1 = GPU — GPU 비어 있음
  local g=$1
  [ "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader -i "$g" | grep -c .)" -eq 0 ] || return 1
  [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$g" | tr -d ' ')" -lt 1000 ] || return 1
  return 0
}
export -f lane_free

worker() {  # $1 = GPU
  g=$1
  while :; do
    [ -s "$LIST" ] || break  # 남은 일이 없으면 끝
    ok=0
    while [ "$ok" -lt 2 ]; do  # 60초 간격 2회 연속 비어 있어야 한다
      if flock "$PICK" bash -c "lane_free $g"; then ok=$((ok + 1)); else ok=0; fi
      [ -s "$LIST" ] || break 2
      [ "$ok" -lt 2 ] && sleep 60
    done
    job=$(flock "$PICK" bash -c "lane_free $g && { head -n 1 '$LIST'; sed -i '1d' '$LIST'; echo $$ > .lane_claim_gpu$g; }")
    [ -z "$job" ] && { sleep 60; continue; }
    set -- $job
    ds=$1; tag=$2; seed=$3; imgsz=$4; rw=$5; rh=$6; bs=$7; shift 7; extra="$*"
    ebs=$(( bs / 2 )); [ "$ebs" -lt 1 ] && ebs=1
    out="runs_cls/v12_val12_${tag}_26s_${imgsz}rectS_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; rm -f ".lane_claim_gpu$g"; continue; fi
    flock "$GATE" sleep 150  # 학습 시작 간격 — train.cache 를 두 런이 동시에 쓰지 않게 한다
    echo "[$(date +%F' '%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY train_field_cls.py --model yolo26s-cls.pt \
        --data "$ds" --imgsz "$imgsz" --rect "$rw" "$rh" --batch "$bs" --multilabel $extra \
        --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src abl12_val12 --imgsz "$imgsz" --rect "$rw" "$rh" --batch "$ebs" --device 0 --multilabel \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
    rm -f ".lane_claim_gpu$g"
  done
}

touch "$LOCK" "$GATE" "$PICK"
echo "[$(date +%F' '%H:%M:%S)] 큐 시작 — 레인 4개 (워크리스트 $(wc -l < "$LIST")행)"
for g in 0 1 2 3; do worker "$g" > "lane_v12abl_gpu$g.log" 2>&1 & done
wait
fails=$(grep -h " FAIL  " lane_v12abl_gpu*.log 2>/dev/null | wc -l)
if [ "$fails" -eq 0 ]; then touch DONE_v12_abl; else touch FAIL_v12_abl; fi
rm -f RUNNING_v12_abl_DO_NOT_STOP.txt
echo "[$(date +%F' '%H:%M:%S)] 큐 종료 — 실패 $fails"
