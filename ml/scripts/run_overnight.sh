#!/bin/bash
# 밤새 큐 — R3(448²) 끝나면 R3 native(640×288)로 이어 붙인다. GPU 를 쉬게 두지 않는다.
#
# 왜 이 순서인가
#   R3 stretch(4.00배)가 해상도 곡선의 상단을 채워 포화 지점을 정한다.
#   R3 native(3.67배)는 비슷한 예산에서 종횡비를 곡선 상단에서 한 번 더 확인한다 —
#   R2 에서는 분류가 동률이고 위치만 나았는데, 해상도가 높아져도 같은지 본다.
#
# 모든 단계가 재개 가능하다 — 결과 파일이 있으면 건너뛴다.
# 환경이 준비될 때까지 기다린다 — 파드 재생성 직후 던지면 전부 0초 만에 실패한다(09-21 경험).
set -u
PIPE=/data/fp_output; WORK=/data/runs/stage3
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/overnight_status.txt
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/on_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }
wait_env() {
  for i in $(seq 1 60); do
    python3 -c 'import yaml, torch, ultralytics' 2>/dev/null && return 0
    sleep 30
  done
  note "FAIL 환경이 30분 안에 준비되지 않았다"; return 1
}

cd "$PIPE" || exit 1
note "밤샘 큐 시작"

# 앞서 돌던 R3 큐가 있으면 끝날 때까지 기다린다
# 앞 큐 대기 — pgrep -f 는 자기 명령줄도 잡으므로 pgrep 자신과 이 스크립트를 뺀다.
# (09-21 에 pkill -f 가 자기 부모 셸을 죽여 재실행이 통째로 날아갔다)
while pgrep -f "[r]un_kfold5_r3.sh" > /dev/null; do sleep 120; done
note "앞 큐 종료 확인"

# r3   — 해상도 곡선 상단(448², 4.00배). 포화 지점을 정한다
# r3n  — 곡선 상단에서 종횡비 재확인(640×288, 3.67배, 정확히 2.2222:1)
# best — **확인된 두 개선의 합.** 모델 m(F1 +0.0194, 5/5) × 입력 480×224 native(+0.0219, 5/5).
#        단순히 더해지면 0.9115 + 0.0413 = 0.9528 로 목표 0.95 를 넘는다. 실제로 더해지는지가 질문이다.
#        nat2 와는 모델만, m 과는 입력만 다르므로 어느 쪽과도 짝 비교가 된다.
# 순서를 바꿨다 (09-21 18:30) — R3 조각 편차가 커서(54분~98분) 일정이 밀린다.
# 7시 전에 **목표 도달 여부**부터 받아야 하므로 best 를 앞으로 당긴다.
# r3n(곡선 상단의 종횡비)은 이미 R2 에서 확인된 결론의 재확인이라 뒤로 미룬다.
for tag in r3 best r3n; do
  wait_env || exit 1
  for k in 0 1 2 3 4; do
    if [ -f "/data/runs/fp_output/kfold5$tag-f$k/seed42/metrics.json" ]; then
      note "SKIP  $tag-f$k (이미 끝남)"; continue
    fi
    cfg=experiments/configs/kfold5$tag-f$k.yaml
    step "$tag-f$k-prepare" python3 src/prepare_cls.py  --config "$cfg"
    step "$tag-f$k-train"   python3 src/train_cls.py    --config "$cfg"
    step "$tag-f$k-eval"    python3 src/evaluate_cls.py --config "$cfg"
  done
  note "$tag 5조각 완료"
done
note "밤샘 큐 끝"
