#!/usr/bin/env bash
# 정상:결함 비율 스캔 — 26s · rectS 1120 · 5클래스(작업 누락·편용접 제외) · 5점 × 시드 3 = 15런
# (11/5 팀장 승인 · ncloud weld-gpu L4×4 · queue_ncloud_template.sh 변형)
#
#   (서버에서) cd /data/kdh/field_cls
#   python3 make_balance_v23456.py   # 먼저 ds_v23456bal{50,60,66,75,80} 생성
#   setsid nohup bash queue_v23456_bal26s.sh > queue_bal26s.log 2>&1 < /dev/null &
#
# 런 배치: 시드-major 순서(seed 바깥·레벨 안쪽) × 레인 round-robin — 동시 시작 4런이 전부
# 다른 ds 를 보게 해 train.cache 경합(11/3 사고)을 피하고, 레인마다 120초 시차를 더 둔다.
# 재시작 안전: 완료 런(metrics.json)은 skip. 평가는 --batch 8 명시(기본 64 OOM, 11/4 실측).
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4   # vCPU 32 / 4레인
PY=/data/venv/bin/python3

SRCS=/data/kdh/field_cls/dataset_v23456
LEVELS="50 60 66 75 80"
SEEDS="42 1337 2026"

JOBS=()
for seed in $SEEDS; do for lv in $LEVELS; do JOBS+=("$lv $seed"); done; done
LANES="0 1 2 3"
N_LANES=4

run_lane() {  # $1 = GPU 번호, $2 = 레인 순번
  local gpu=$1 idx=$2 i=0
  for job in "${JOBS[@]}"; do
    if [ $((i % N_LANES)) -eq "$idx" ]; then
      set -- $job; lv=$1; seed=$2
      out="runs_cls/v23456bal${lv}_26s_1120rectS_s${seed}"
      if [ -f "$out/metrics.json" ]; then echo "skip $out"
      else
        echo "[$(date +%H:%M:%S)] gpu$gpu start $out"
        CUDA_VISIBLE_DEVICES=$gpu $PY train_field_cls.py --model yolo26s-cls.pt \
            --data "ds_v23456bal${lv}" --imgsz 1120 --rect 1493 1120 \
            --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
          && CUDA_VISIBLE_DEVICES=$gpu $PY eval_field_cls.py --weights "$out/weights/last.pt" \
               --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 \
               --exclude "작업 누락" "편용접" \
               --out "$out/metrics.json" --preds "$out/preds.csv" \
          && echo "[$(date +%H:%M:%S)] gpu$gpu done  $out" || echo "[$(date +%H:%M:%S)] gpu$gpu FAIL  $out"
      fi
    fi
    i=$((i + 1))
  done
}

idx=0
for gpu in $LANES; do
  ( sleep $((idx * 120)); run_lane "$gpu" "$idx" ) >> "lane_bal26s_gpu$gpu.log" 2>&1 &
  idx=$((idx + 1))
done
wait
cat lane_bal26s_gpu*.log | grep -E "done|FAIL" | sort
touch DONE_bal26s
echo "== 비율 스캔 큐 완료 $(date) =="
