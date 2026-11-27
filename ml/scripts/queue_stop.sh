#!/usr/bin/env bash
# 큐를 멈춘다. 끝난 조각은 모두 남고, 다시 실행하면 남은 것부터 이어진다.
#
#   bash scripts/queue_stop.sh          큐만 멈춘다 (돌고 있는 학습은 끝까지 간 뒤 멈춤)
#   bash scripts/queue_stop.sh --now    돌고 있는 학습까지 즉시 중단
#
# pkill -f 를 쓰지 않는다 — 패턴이 자기 명령줄에도 맞아 자신을 죽인다 (사고 ②).
set -u
NOW=${1:-}

pids=$(ps -eo pid,args | awk '/run_hp_stage[0-9]*[.]sh/ && !/awk/ {print $1}')
if [ -n "$pids" ]; then
    echo "큐 스크립트 정지: $pids"
    echo "$pids" | xargs -r kill
else
    echo "돌고 있는 큐 스크립트가 없다"
fi

if [ "$NOW" = "--now" ]; then
    tp=$(ps -eo pid,args | awk '/train_cls[.]py|evaluate_cls[.]py/ && !/awk/ {print $1}')
    if [ -n "$tp" ]; then
        echo "학습·평가 프로세스 정지: $tp"
        echo "$tp" | xargs -r kill
    fi
fi
sleep 3

R=/data/runs/fp_output
count() { ls -1 $1 2>/dev/null | wc -l; }
echo
echo "=== 남은 프로세스 ==="
echo "큐 스크립트 $(ps -eo args | awk '/run_hp_stage[0-9]*[.]sh/ && !/awk/' | wc -l)개 · 학습 $(ps -eo args | awk '/train_cls[.]py/ && !/awk/' | wc -l)개"
echo
echo "=== 저장된 결과 (취소해도 안 사라진다) ==="
echo "1차 전수조사       $(count "$R/g9-*/seed42/metrics.json") / 75"
echo "2차 선별           $(count "$R/hp[23]-*-f0/seed42/eval_last/metrics.json") / 11"
echo "2차 확정(e45)      $(count "$R/hp4-*/seed42/eval_last/metrics.json") / 5"
echo "기준선 시드 42     $(count "$R/hp1-f*/seed42/eval_last/metrics.json") / 5"
echo "기준선 시드 1337   $(count "$R/hp1-f*/seed1337/eval_last/metrics.json") / 5"
echo "기준선 시드 2026   $(count "$R/hp1-f*/seed2026/eval_last/metrics.json") / 5"
echo "대안 깨끗한 재측정 $(count "$R/hpc-*/seed42/eval_last/metrics.json") / 10"
echo
echo "다시 돌리려면: bash scripts/queue_resume.sh"
