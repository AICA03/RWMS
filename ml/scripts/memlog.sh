#!/bin/bash
# 컨테이너 RAM·GPU 를 10초마다 /data 에 남긴다. 파드가 죽어도 기록이 남는다.
#
# 왜 필요한가 — 09-21 에 448² 학습이 컨테이너 RAM 한도(24GiB)를 넘겨 파드를 죽였는데,
# 그때 기록이 없어 GPU 문제로 오진했다. 최고점을 남겨야 사후에 원인을 가릴 수 있다.
set -u
OUT=${1:-/data/runs/stage3/memlog.txt}
LIM=$(cat /sys/fs/cgroup/memory.max 2>/dev/null || cat /sys/fs/cgroup/memory/memory.limit_in_bytes)
echo "한도 $((LIM/1024/1024)) MiB · 시작 $(date '+%F %T')" >> "$OUT"
PEAK=0
while true; do
  CUR=$(cat /sys/fs/cgroup/memory.current 2>/dev/null || cat /sys/fs/cgroup/memory/memory.usage_in_bytes)
  [ "$CUR" -gt "$PEAK" ] && PEAK=$CUR
  G=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits)
  printf '%s  RAM %5d MiB (%3d%%)  최고 %5d (%3d%%)  GPU %5d\n' "$(date '+%T')" \
    $((CUR/1024/1024)) $((CUR*100/LIM)) $((PEAK/1024/1024)) $((PEAK*100/LIM)) "$G" >> "$OUT"
  sleep 10
done
