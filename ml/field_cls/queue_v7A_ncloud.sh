#!/usr/bin/env bash
# 트랙 A 재검증 — ds_v7(5클래스) · softmax(현행, --multilabel 없음) · rectS 1120 · 30에폭 · 기본 하이퍼파라미터
# 26s × 시드 42/1337/2026 = 3런 (11/6 팀장 지시, ncloud L4×4 3레인 병렬 — GIST 외부 점유로 이전).
# 트랙 B(26s·BCE×시드)와 같은 ds_v7·입력 → A/B 직접 비교. 재시작 안전(metrics.json skip).
# 평가 --batch 8(기본 64 OOM, 11/4 실측). 레인 120s 시차로 train.cache 경합 방지.
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
SRCS=/data/kdh/field_cls/dataset_v7

run_one() {  # $1=GPU  $2=시드  $3=시작지연(초)
  sleep "$3"
  out="runs_cls/v7A_26s_1120rectS_s$2"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; return; fi
  echo "[$(date +%F' '%H:%M:%S)] gpu$1 start $out"
  CUDA_VISIBLE_DEVICES=$1 $PY train_field_cls.py --model yolo26s-cls.pt \
      --data ds_v7 --imgsz 1120 --rect 1493 1120 \
      --epochs 30 --seed "$2" --device 0 --workers 4 --out "$out" \
    && CUDA_VISIBLE_DEVICES=$1 $PY eval_field_cls.py --weights "$out/weights/last.pt" \
         --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 \
         --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%F' '%H:%M:%S)] gpu$1 done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$1 FAIL  $out"
}

run_one 0 42   0   >> lane_v7A_gpu0.log 2>&1 &
run_one 1 1337 120 >> lane_v7A_gpu1.log 2>&1 &
run_one 2 2026 240 >> lane_v7A_gpu2.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_v7A_gpu*.log | sort
touch DONE_v7A
echo "== 트랙 A 재검증(ncloud) 완료 $(date) =="
