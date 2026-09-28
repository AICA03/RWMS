#!/usr/bin/env bash
# 멈춘 큐를 이어서 돌린다. 끝난 조각은 건너뛴다.
# 중간에 죽은 학습은 results.csv 줄 수로 알아내 다시 돈다 — 덜 돈 모델을 완주로 보지 않는다.
set -u
cd /data/fp_output || exit 1
if ps -eo args | awk '/run_hp_stage7[.]sh/ && !/awk/' | grep -q .; then
    echo "이미 돌고 있다"; exit 0
fi
setsid nohup bash scripts/run_hp_stage7.sh >> /data/runs/stage3/hp.log 2>&1 </dev/null &
sleep 5
echo "재개했다 ($(ps -eo args | awk '/run_hp_stage7[.]sh/ && !/awk/' | wc -l)개)"
echo "확인: cat /data/runs/stage3/hp7_status.txt"
