#!/bin/bash
# 사전 점검 — 고해상도 학습이 컨테이너 메모리를 얼마나 쓰는지 잰다.
#
# 왜 필요한가
#   448² 학습을 시작하면 1~2분 만에 파드가 재생성된다(09-21 두 번). GPU 는 10.1/32GB 로
#   여유가 있으므로 GPU OOM 이 아니다. 컨테이너 RAM 한도(24GiB)를 넘는지 확인해야 한다.
#
#   4단계 설계안 §8 이 "고해상도에서 배치 128 이 안 들어갈 수 있다"고 적어둔 그 점검이다.
#   fold 방식으로 재설계하면서 빠뜨렸다.
#
# 메모리 기록을 /data 에 남긴다 — 파드가 죽어도 남는 곳이다.
set -u
CFG=${1:?config 경로}
OUT=${2:?기록 파일}
PIPE=/data/fp_output
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
LIMIT=$(cat /sys/fs/cgroup/memory.max 2>/dev/null || cat /sys/fs/cgroup/memory/memory.limit_in_bytes)
: > "$OUT"
echo "한도 $((LIMIT/1024/1024/1024)) GiB · config $CFG" >> "$OUT"

( while true; do
    cur=$(cat /sys/fs/cgroup/memory.current 2>/dev/null || cat /sys/fs/cgroup/memory/memory.usage_in_bytes)
    gpu=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits)
    printf '%s  RAM %5d MiB (%3d%%)  GPU %5d MiB\n' "$(date '+%T')" \
      $((cur/1024/1024)) $((cur*100/LIMIT)) "$gpu" >> "$OUT"
    sleep 5
  done ) &
WATCH=$!
trap "kill $WATCH 2>/dev/null" EXIT

cd "$PIPE" || exit 1
timeout 300 python3 src/train_cls.py --config "$CFG" >> "${OUT}.train" 2>&1
echo "학습 종료 코드 $? (124=시간초과로 정상 중단)" >> "$OUT"
