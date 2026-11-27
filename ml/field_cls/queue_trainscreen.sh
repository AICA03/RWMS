#!/usr/bin/env bash
# 훈련셋 정상 라벨 스크리닝 추론 — 독립 패널 15런 × train 6,896장 preds (11/9 팀장 지시 "훈련셋 검수")
# 패널: v8{A,B}bal40(정상 4,303 비학습) · v7{A,bce}(8차 530 비학습) · vxs7_26s(7차 비학습, 7클래스) × 시드 3
# 출력: runs_cls/<run>/{metrics_train.json, preds_train.csv} — 기존 metrics.json(큐 skip 마커) 불변.
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_trainscreen.sh > queue_trainscreen.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
PY=/data/venv/bin/python3
LIST=.trainscreen_worklist
LOCK=.trainscreen_worklist.lock
touch RUNNING_trainscreen_DO_NOT_STOP.txt

# run  ml(0|1)
cat > "$LIST" << 'EOF'
v8Abal40_26s_1120rectS_s42 0
v8Abal40_26s_1120rectS_s1337 0
v8Abal40_26s_1120rectS_s2026 0
v8Bbal40_26s_1120rectS_s42 1
v8Bbal40_26s_1120rectS_s1337 1
v8Bbal40_26s_1120rectS_s2026 1
v7A_26s_1120rectS_s42 0
v7A_26s_1120rectS_s1337 0
v7A_26s_1120rectS_s2026 0
v7bce_26s_1120rectS_s42 1
v7bce_26s_1120rectS_s1337 1
v7bce_26s_1120rectS_s2026 1
vxs7_26s_1120rectS_s42 0
vxs7_26s_1120rectS_s1337 0
vxs7_26s_1120rectS_s2026 0
EOF

pop() { flock "$LOCK" bash -c "head -n 1 '$LIST'; sed -i '1d' '$LIST'"; }

worker() {
  g=$1
  sleep $((g * 10))
  while :; do
    job=$(pop)
    [ -z "$job" ] && break
    set -- $job
    run=$1; mlf=$2
    ml=""
    [ "$mlf" = "1" ] && ml="--multilabel"
    out="runs_cls/$run"
    if [ -f "$out/metrics_train.json" ]; then echo "skip $run"; continue; fi
    echo "[$(date +%H:%M:%S)] gpu$g start $run"
    CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
        --src dataset_v7 dataset_v8add --split train --imgsz 1120 --rect 1493 1120 \
        --batch 8 --device 0 $ml --out "$out/metrics_train.json" --preds "$out/preds_train.csv" \
      && echo "[$(date +%H:%M:%S)] gpu$g done  $run" || echo "[$(date +%H:%M:%S)] gpu$g FAIL  $run"
  done
}

touch "$LOCK"
worker 0 >> lane_trainscreen_gpu0.log 2>&1 &
worker 1 >> lane_trainscreen_gpu1.log 2>&1 &
worker 2 >> lane_trainscreen_gpu2.log 2>&1 &
worker 3 >> lane_trainscreen_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_trainscreen_gpu*.log | sort
n_ok=$(ls runs_cls/*/metrics_train.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 15 ]; then touch DONE_trainscreen; else touch FAIL_trainscreen; fi
rm -f RUNNING_trainscreen_DO_NOT_STOP.txt
echo "== 훈련셋 스크리닝 15런 완료 $(date) — metrics_train $n_ok/15 =="
