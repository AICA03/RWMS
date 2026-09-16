#!/bin/bash
# 실험을 순서대로 돌린다 — 준비 → 학습(설정의 시드 전부) → 시드별 평가.
# GPU가 1장이므로 동시에 돌리지 않는다. 한 실험이 실패해도 다음으로 넘어간다.
#
# 사용: setsid nohup bash scripts/run_queue.sh > /data/runs/fp_output/queue.out 2>&1 < /dev/null &

set -u
cd /data/fp_output
export YOLO_CONFIG_DIR=/data/.config/Ultralytics
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
LOG=$RUNS/queue.log
mkdir -p $RUNS

# 1단계 모델 크기 — 시드 5개. exp-0017(n)을 먼저 돌려 exp-0002 재현을 확인한 뒤 큰 쪽으로 간다
CONFIGS="exp-0017 exp-0013 exp-0014 exp-0015 exp-0016"

echo "===== 큐 시작 $(date '+%F %T') =====" >> $LOG
echo "대상: $CONFIGS" >> $LOG

for C in $CONFIGS; do
    START=$(date '+%F %T')
    echo "----- $C 시작 $START -----" >> $LOG

    if ! python3 src/prepare_cls.py --config experiments/configs/$C.yaml >> $LOG 2>&1; then
        echo "!! $C 데이터 준비 실패 — 건너뜀" >> $LOG
        continue
    fi

    if ! python3 -u src/train_cls.py --config experiments/configs/$C.yaml > $RUNS/$C.train.log 2>&1; then
        echo "!! $C 학습 실패 — $RUNS/$C.train.log 확인" >> $LOG
        continue
    fi

    SEEDS=$(python3 -c "import sys, yaml; print(' '.join(str(s) for s in yaml.safe_load(open('experiments/configs/%s.yaml' % sys.argv[1]))['seed']))" $C)
    for S in $SEEDS; do
        if ! python3 src/evaluate_cls.py --config experiments/configs/$C.yaml --seed $S >> $LOG 2>&1; then
            echo "!! $C 시드 $S 평가 실패" >> $LOG
        fi
    done

    echo "----- $C 완료 $(date '+%F %T') (시작 $START) -----" >> $LOG
done

echo "===== 큐 종료 $(date '+%F %T') =====" >> $LOG
