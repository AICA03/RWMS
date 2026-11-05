#!/usr/bin/env bash
# 트랙 B 비율 실험 — 26s·rectS 1120·BCE × {3.5:1, 3:1, 2.5:1} × 시드 3 = 9런 (11/6 팀장 지시)
# 5시드 큐(queue_v7_bce.sh)에 이어붙이기: 레인별로 선행 런의 metrics.json 완료를 기다렸다가
# (GPU 순간-유휴 훔치기 금지 — lane0 의 s42→s777 사이 틈 보호) 작업 목록에서 flock 으로
# 하나씩 집어간다. 긴 런(bal35) 먼저. 완료 런 skip — 재시작 안전. 평가 --batch 8 --multilabel.
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v7_bce_ratio.sh > queue_v7bce_ratio.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
SRCS=/data/kdh/field_cls/dataset_v7
LIST=.ratio_worklist
LOCK=.ratio_worklist.lock

$PY make_balance_v7.py || exit 1

cat > "$LIST" << 'EOF'
bal35 42
bal35 1337
bal35 2026
bal30 42
bal30 1337
bal30 2026
bal25 42
bal25 1337
bal25 2026
EOF

wait_file() { while [ ! -f "$1" ]; do sleep 60; done; }

pop() {  # 작업 하나 원자적으로 꺼내기 (빈 목록이면 빈 문자열)
  flock "$LOCK" bash -c "head -n 1 '$LIST'; sed -i '1d' '$LIST'"
}

worker() {  # $1 = GPU
  g=$1
  case $g in  # 선행 5시드 큐의 해당 레인 종료 대기
    0) wait_file runs_cls/v7bce_26s_1120rectS_s42/metrics.json
       wait_file runs_cls/v7bce_26s_1120rectS_s777/metrics.json ;;
    1) wait_file runs_cls/v7bce_26s_1120rectS_s1337/metrics.json ;;
    2) wait_file runs_cls/v7bce_26s_1120rectS_s2026/metrics.json ;;
    3) wait_file runs_cls/v7bce_26s_1120rectS_s7/metrics.json ;;
  esac
  echo "[$(date +%H:%M:%S)] gpu$g 레인 확보"
  while :; do
    job=$(pop)
    [ -z "$job" ] && break
    set -- $job
    bal=$1; seed=$2
    out="runs_cls/v7bce_26s_1120rectS_${bal}_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY train_field_cls.py --model yolo26s-cls.pt \
        --data "ds_v7$bal" --imgsz 1120 --rect 1493 1120 --multilabel \
        --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 --multilabel \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK"
worker 0 >> lane_ratio_gpu0.log 2>&1 &
worker 1 >> lane_ratio_gpu1.log 2>&1 &
worker 2 >> lane_ratio_gpu2.log 2>&1 &
worker 3 >> lane_ratio_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_ratio_gpu*.log | sort
n_ok=$(ls runs_cls/v7bce_26s_1120rectS_bal*_s*/metrics.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 9 ]; then touch DONE_v7bce_ratio; else touch FAIL_v7bce_ratio; fi
echo "== 트랙 B 비율 9런 완료 $(date) — metrics $n_ok/9 =="
