#!/bin/bash
# 09-22 밤 큐 — 내일 07:00 까지만 돌린다. 그 뒤에는 멈춘다(사용자 지시).
#
# 무엇을 돌리나
#   ① best-seeds — 최선 후보(모델 m x 480x224)를 시드 1337·2026 으로 반복한다.
#      25차가 시드 1개로 끝나 학습 시드 흔들림을 못 쟀다. 보고서에 한계로 적은 항목이다.
#      exp.id 가 kfold5best-f{k} 라 seed42 옆에 쌓인다. 조각당 학습 2회.
#   ② m320 — 모델 m 에서 정사각 320(2.04배) 대 원본비율 480x224(2.14배).
#      22차의 "원본비율이 낫다"는 모델 s 에서 잰 값이고 m 에서 재확인한 적이 없다.
#
# 왜 증강(5단계)이 아닌가
#   `src/train_cls.py` 가 `augment.enabled: true` 를 막는다 — 5단계는 코드부터 짜야 한다.
#   밤사이 새 학습 코드를 짜서 돌리지 않는다. 팀이 5단계 착수를 정한 뒤에 한다.
#
# 규칙
#   · 앞 큐(r3n)가 끝났는지는 **결과 파일 개수**로 본다. 프로세스 이름으로 보지 않는다
#     (09-21 에 pgrep -f 가 자기 명령줄을 잡아 11시간을 잃었다)
#   · 끝난 조각은 건너뛴다. 죽어도 다시 실행하면 이어진다
#   · 07:00 안에 끝낼 수 없는 학습은 **시작하지 않는다**
set -u
PIPE=/data/fp_output; WORK=/data/runs/stage3; RUNS=/data/runs/fp_output
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/night0922_status.txt
STOP=$(date -d 'tomorrow 07:00' +%s)

note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/n0922_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

cd "$PIPE" || exit 1
note "밤 큐 시작 — 정지 예정 $(date -d @$STOP '+%F %T')"

# ① 앞 큐(r3n) 가 5조각을 다 채울 때까지 기다린다 — 결과 파일로 판단한다
while [ "$(ls -1 $RUNS/kfold5r3n-f*/seed42/metrics.json 2>/dev/null | wc -l)" -lt 5 ]; do
  [ "$(date +%s)" -ge "$STOP" ] && { note "07:00 지남 — 앞 큐를 더 기다리지 않고 종료"; exit 0; }
  sleep 120
done
note "앞 큐(r3n) 5조각 완료 확인"

# ② 환경 확인 — 파드가 재생성됐으면 패키지가 아직 없다
for i in $(seq 1 60); do
  python3 -c 'import yaml, torch, ultralytics' 2>/dev/null && { note "환경 준비됨"; break; }
  [ "$i" = 60 ] && { note "FAIL 환경이 30분 안에 준비되지 않았다 — 중단"; exit 1; }
  sleep 30
done

run_tag() {
  local tag="$1" cfgpre="$2" runpre="$3" seeddir="$4" reserve="$5"
  for k in 0 1 2 3 4; do
    if [ -f "$RUNS/$runpre-f$k/$seeddir/metrics.json" ]; then
      note "SKIP  $tag-f$k (이미 끝남)"; continue
    fi
    if [ "$(( $(date +%s) + reserve ))" -ge "$STOP" ]; then
      note "STOP  $tag-f$k 은 07:00 안에 못 끝낸다 — 시작하지 않는다"; return 1
    fi
    local cfg="experiments/configs/$cfgpre-f$k.yaml"
    step "$tag-f$k-prepare" python3 src/prepare_cls.py  --config "$cfg"
    step "$tag-f$k-train"   python3 src/train_cls.py    --config "$cfg"
    step "$tag-f$k-eval"    python3 src/evaluate_cls.py --config "$cfg"
  done
  note "$tag 5조각 완료"
}

# 조각당 학습 2회라 여유를 6000초로 둔다 (최선 후보 조각당 32~51분)
run_tag bestseeds kfold5best-seeds kfold5best seed2026 6000
# 조각당 학습 1회
run_tag m320      kfold5m320       kfold5m320 seed42   3600

note "밤 큐 끝 — 여기서 멈춘다. 다음 조건은 팀 결정 뒤에 넣는다"
