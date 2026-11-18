#!/usr/bin/env bash
# 11/18 팀장 지시(「신규구조」 세션) — 구조 비교 2단계 15런. 1단계(queue_v11_struct1.sh)에서 정한 지우기 설정으로 돌린다.
#   ERASE=on  → 무작위 지우기 켬(태그 Boc6nomv…)    ERASE=off → 끔(--noerase · 태그 Boc6nomvne…)   ← 반드시 준다
#
#   종류     입력                                         묶음              백본              런 이름 꼬리
#   refg     기준(4:3 크롭 → 1493×1120)                   크기별 묶음       yolo26s           g_26s_1120rectS
#   A        박스 + 50px 밖을 검정 → 1493×1120            크기별 묶음       yolo26s           gA_26s_1120rectS
#   B        박스 + 50px 만 잘라 원본 크기(상한 2.2백만)  크기별 묶음       yolo26s           gB_26s_tight22
#   r18      기준                                         표준(무작위)      ResNet-18         _r18_1120rectS
#   effb0    기준                                         표준(무작위)      EfficientNet-B0   _effb0_1120rectS
# 전 조건 공통: ds_v11_811oc6 · 트랙 B · 30에폭 · 배치 16(기본값) · workers 4 · 하이퍼파라미터 기본값 · 자르기 끔 · 자리 옮기는 5종 끔 ·
# 시드 42 · 1337 · 2026 · 평가 811 검증 1,205장(811c 라벨) · last.pt.
# refg · A · B 는 같은 --max-pixels 를 받아 "같은 사진 16장 · 같은 순서"로 학습한다(로그의 group batches crc 가 같아야 한다).
# r18 · effb0 은 1단계의 같은 지우기 설정 런(Boc6nomv / Boc6nomvne — 표준 묶음 · yolo26s)과 견준다.
# 순서 = 워크리스트의 위에서 아래(구조 세 조건 먼저 · 메모리가 빠듯한 effb0 은 맨 뒤). 완료 런(metrics.json 있음)은 건너뛴다.
#
#   (서버에서) cd /data/kdh/field_cls
#   ERASE=off setsid nohup bash queue_v11_struct2.sh > queue_v11_struct2.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True  # 크기가 바뀌는 묶음의 메모리 조각 방지 — 계산 결과와 무관
PY=/data/venv/bin/python3
LIST=.v11struct2_worklist
LOCK=.v11struct2_worklist.lock
GATE=.v11struct2_start.lock
BB=bead_boxes_811c.csv
MP=2200000

case "${ERASE:-}" in
  on)  BASE=Boc6nomv;   AUG="--nocrop --nomove" ;;
  off) BASE=Boc6nomvne; AUG="--nocrop --nomove --noerase" ;;
  *)   echo "ERASE=on 또는 ERASE=off 를 줄 것(1단계에서 정한 지우기 설정)"; exit 1 ;;
esac

[ -f ds_v11_811oc6/multihot.csv ] || { echo "데이터셋 없음: ds_v11_811oc6"; exit 1; }
for r in dataset_v7cc dataset_v11add_811c; do
  [ -f "$r/val_manifest.csv" ] && [ -d "$r/val/images" ] || { echo "평가 루트 없음: $r"; exit 1; }
done
for f in train_field_struct.py bead_view.py "$BB" models/yolo11-cls-efficientnetb0.yaml; do
  [ -f "$f" ] || { echo "파일 없음: $f"; exit 1; }
done
grep -q -- "--box-mode" eval_field_cls.py || { echo "eval_field_cls.py 에 --box-mode 가 없다 — 최신본을 올릴 것"; exit 1; }

echo "v11 구조 비교 2단계 15런 가동 중 ($(date '+%F %T') 시작 · 지우기 $ERASE · gpu0~3) — 끝나기 전에 서버를 끄지 마세요 (김대호 · 신규구조 세션)" > RUNNING_v11_struct2_DO_NOT_STOP.txt
rm -f DONE_v11_struct2 FAIL_v11_struct2

if [ ! -f "$LIST" ]; then  # 재시작이면 남은 행을 그대로 이어 간다
  : > "$LIST"
  for seed in 42 1337 2026; do for kind in refg A B; do echo "$kind $seed" >> "$LIST"; done; done
  for kind in r18 effb0; do for seed in 42 1337 2026; do echo "$kind $seed" >> "$LIST"; done; done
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
    kind=$1; seed=$2
    case "$kind" in
      refg)  name="${BASE}g_26s_1120rectS";   targs="--bead-boxes $BB --max-pixels $MP --group-batches --model yolo26s-cls.pt"; eargs="" ;;
      A)     name="${BASE}gA_26s_1120rectS";  targs="--bead-boxes $BB --box-mode mask --max-pixels $MP --group-batches --model yolo26s-cls.pt"; eargs="--bead-boxes $BB --box-mode mask" ;;
      B)     name="${BASE}gB_26s_tight22";    targs="--bead-boxes $BB --box-mode tight --max-pixels $MP --group-batches --model yolo26s-cls.pt"; eargs="--bead-boxes $BB --box-mode tight --max-pixels $MP" ;;
      r18)   name="${BASE}_r18_1120rectS";    targs="--tv-norm --model yolo11-cls-resnet18.yaml"; eargs="" ;;
      effb0) name="${BASE}_effb0_1120rectS";  targs="--tv-norm --model models/yolo11-cls-efficientnetb0.yaml"; eargs="" ;;
      *) echo "모르는 종류: $kind"; continue ;;
    esac
    out="runs_cls/v11_811_${name}_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    flock "$GATE" sleep 150  # 학습 시작 간격 — train.cache 를 두 런이 동시에 쓰지 않게 한다
    echo "[$(date +%F' '%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY train_field_struct.py $targs \
        --data ds_v11_811oc6 --imgsz 1120 --rect 1493 1120 --multilabel $AUG \
        --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src dataset_v7cc dataset_v11add_811c --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 --multilabel $eargs \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK" "$GATE"
worker 0 >> lane_v11struct2_gpu0.log 2>&1 &
worker 1 >> lane_v11struct2_gpu1.log 2>&1 &
worker 2 >> lane_v11struct2_gpu2.log 2>&1 &
worker 3 >> lane_v11struct2_gpu3.log 2>&1 &
wait
grep -h -E " done  | FAIL  " lane_v11struct2_gpu*.log | sort
n_ok=$(ls runs_cls/v11_811_${BASE}g*_s*/metrics.json runs_cls/v11_811_${BASE}_r18_*/metrics.json runs_cls/v11_811_${BASE}_effb0_*/metrics.json 2>/dev/null | wc -l)
if grep -q " FAIL  " lane_v11struct2_gpu*.log; then touch FAIL_v11_struct2; else touch DONE_v11_struct2; fi
rm -f RUNNING_v11_struct2_DO_NOT_STOP.txt
echo "== v11 구조 비교 2단계 완료 $(date) — metrics $n_ok개 / 15 =="
