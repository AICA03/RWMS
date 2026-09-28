#!/usr/bin/env bash
# 멈춘 큐를 이어서 돌린다. 끝난 조각은 건너뛴다.
# 중간에 죽은 학습은 results.csv 줄 수로 알아내 다시 돈다 — 덜 돈 모델을 완주로 보지 않는다.
#
# 09-28 17:30 — 이어받는 큐를 stage7 에서 stage8 로 바꿨다. stage7 은 START_CUTOFF
# (09-28 21:00) 을 넘기면 남은 조각을 시작하지 않고 바로 끝나므로, 재개에 쓰면 아무 일도
# 하지 않는다. stage8 은 같은 대안 10회를 5조각까지 채우고 끝난 조각은 건너뛴다.
set -u
cd /data/fp_output || exit 1
if ps -eo args | awk '/run_hp_stage[78][.]sh/ && !/awk/' | grep -q .; then
    echo "이미 돌고 있다"; exit 0
fi
setsid nohup bash scripts/run_hp_stage8.sh >> /data/runs/stage3/hp8.log 2>&1 </dev/null &
sleep 5
echo "재개했다 ($(ps -eo args | awk '/run_hp_stage8[.]sh/ && !/awk/' | wc -l)개)"
echo "확인: cat /data/runs/stage3/hp8_status.txt"
