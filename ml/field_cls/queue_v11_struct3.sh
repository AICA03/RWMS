#!/usr/bin/env bash
# 11/20 팀장 지시("큐에 넣어주세요") — 구조 비교 3단계: B 가변 입력을 보통(무작위) 묶음으로 3런(시드 42 · 1337 · 2026).
#   2단계의 B 는 「크기순 같은 묶음」과 함께 돌아 그 묶음 방식 자체가 미검을 +23장 늘린 교란이 있었다. 이번엔 묶음을 지금까지의
#   모든 런과 같은 보통(무작위) 방식으로 두고 기존 기준 Boc6nocrop(표준 묶음 · 자르기 끔 · 이동 켬 · 지우기 켬)과 같은 시드로 견준다.
#   B = 라벨러 비드 박스 + 50px 만 잘라 원본 크기 그대로. 가로·세로가 FIT_BOX 를 넘는 사진만 그 안에 들어가게 비율을 지켜 줄인다
#   (보통 묶음은 안에서 가장 큰 가로 × 가장 큰 세로로 검정을 채우므로 한 묶음 화소 ≤ W×H×16 — 2.2백만 화소 상한만으로는 못 막는다).
#   전 조건 공통: ds_v11_811oc6 · 트랙 B · 30에폭 · 배치 16 · workers 4 · 하이퍼파라미터 기본값 · 평가 811 검증 1,205장(811c) · last.pt.
#   코드는 struct3/ 의 사본을 쓴다(분류 세션이 쓰는 본 폴더의 train_field_cls.py · eval_field_cls.py 를 덮어쓰지 않는다).
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash struct3/queue_v11_struct3.sh 3 > queue_v11_struct3.log 2>&1 < /dev/null &
#   인자 = 쓸 GPU 번호들(예: "3" 또는 "3 0 1 2"). 레인을 나중에 더 붙이려면 같은 명령을 다른 GPU 번호로 한 번 더(워크리스트를 같이 쓴다).
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True  # 크기가 바뀌는 묶음의 메모리 조각 방지 — 계산 결과와 무관
PY=/data/venv/bin/python3
S=struct3
LIST=.v11struct3_worklist
LOCK=.v11struct3_worklist.lock
GATE=.v11struct3_start.lock
BB=bead_boxes_811c.csv
FB="3200 760"
TAG="Boc6nocropB_26s_tight3200x760"

[ $# -ge 1 ] || { echo "쓸 GPU 번호를 준다 (예: 3 또는 3 0 1 2)"; exit 1; }
[ -f ds_v11_811oc6/multihot.csv ] || { echo "데이터셋 없음: ds_v11_811oc6"; exit 1; }
for r in dataset_v7cc dataset_v11add_811c; do
  [ -f "$r/val_manifest.csv" ] && [ -d "$r/val/images" ] || { echo "평가 루트 없음: $r"; exit 1; }
done
for f in $S/train_field_struct.py $S/bead_view.py $S/eval_field_cls.py $S/train_field_cls.py $S/field_labels.py "$BB" yolo26s-cls.pt; do
  [ -f "$f" ] || { echo "파일 없음: $f"; exit 1; }
done
grep -q -- "--fit-box" $S/train_field_struct.py && grep -q -- "--fit-box" $S/eval_field_cls.py || { echo "struct3 코드가 옛 판이다(--fit-box 없음)"; exit 1; }

echo "v11 구조 비교 3단계(B 보통 묶음 · fit-box $FB) 3런 가동 중 ($(date '+%F %T') 시작 · gpu $*) — 끝나기 전에 서버를 끄지 마세요 (김대호 · 신규구조 세션)" > RUNNING_v11_struct3_DO_NOT_STOP.txt
rm -f DONE_v11_struct3 FAIL_v11_struct3

if [ ! -f "$LIST" ]; then  # 재시작이면 남은 행을 그대로 이어 간다
  : > "$LIST"
  for seed in 42 1337 2026; do echo "$seed" >> "$LIST"; done
fi

pop() {  # 작업 하나 원자적으로 꺼내기 (빈 목록이면 빈 문자열)
  flock "$LOCK" bash -c "head -n 1 '$LIST'; sed -i '1d' '$LIST'"
}

worker() {  # $1 = GPU
  g=$1
  while :; do
    seed=$(pop)
    [ -z "$seed" ] && break
    out="runs_cls/v11_811_${TAG}_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    flock "$GATE" sleep 150  # 학습 시작 간격 — train.cache 를 두 런이 동시에 쓰지 않게 한다
    echo "[$(date +%F' '%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY $S/train_field_struct.py --bead-boxes $BB --box-mode tight --fit-box $FB --model yolo26s-cls.pt \
        --data ds_v11_811oc6 --imgsz 1120 --rect 1493 1120 --multilabel --nocrop \
        --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY $S/eval_field_cls.py --weights "$out/weights/last.pt" \
           --src dataset_v7cc dataset_v11add_811c --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 --multilabel \
           --bead-boxes $BB --box-mode tight --fit-box $FB --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK" "$GATE"
for g in "$@"; do worker "$g" >> "lane_v11struct3_gpu$g.log" 2>&1 & done
wait
grep -h -E " done  | FAIL  " lane_v11struct3_gpu*.log | sort
n_ok=$(ls runs_cls/v11_811_${TAG}_s*/metrics.json 2>/dev/null | wc -l)
if grep -q " FAIL  " lane_v11struct3_gpu*.log; then touch FAIL_v11_struct3; elif [ "$n_ok" -ge 3 ]; then touch DONE_v11_struct3; fi
pgrep -f "$S/train_field_struct.py" > /dev/null || rm -f RUNNING_v11_struct3_DO_NOT_STOP.txt  # 다른 호출의 레인이 아직 돌면 마커를 둔다
echo "== v11 구조 비교 3단계 이 호출 끝 $(date) — metrics $n_ok개 / 3 =="
