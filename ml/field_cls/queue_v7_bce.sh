#!/usr/bin/env bash
# 트랙 B(sigmoid+BCE) 재검증 — 26s · rectS 1120 · 5클래스(ds_v7) × 시드 5 (11/5 팀장 지시, ncloud L4×4)
# 레인: gpu0 = s42 → s777 직렬(2런), gpu1~3 = s1337/s2026/s7. 신규 ds 캐시 경합 방지는
# 사전 게이트(1에폭)가 train.cache 를 미리 구워 해소 — 그래도 120초 시차 유지(관행).
# 완료 런(metrics.json) skip — 재시작 안전. 평가는 --batch 8 고정(11/4 OOM 교훈) + --multilabel.
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v7_bce.sh > queue_v7bce.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
SRCS=/data/kdh/field_cls/dataset_v7

run_one() {  # $1 = GPU, $2 = 시드, $3 = 시작 지연(초)
  sleep "$3"
  out="runs_cls/v7bce_26s_1120rectS_s$2"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; return; fi
  echo "[$(date +%H:%M:%S)] gpu$1 start $out"
  CUDA_VISIBLE_DEVICES=$1 $PY train_field_cls.py --model yolo26s-cls.pt \
      --data ds_v7 --imgsz 1120 --rect 1493 1120 --multilabel \
      --epochs 30 --seed "$2" --device 0 --workers 4 --out "$out" \
    && CUDA_VISIBLE_DEVICES=$1 $PY eval_field_cls.py --weights "$out/weights/last.pt" \
         --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 --multilabel \
         --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] gpu$1 done  $out" || echo "[$(date +%H:%M:%S)] gpu$1 FAIL  $out"
}

lane0() { run_one 0 42 0; run_one 0 777 0; }
lane0              >> lane_v7bce_gpu0.log 2>&1 &
run_one 1 1337 120 >> lane_v7bce_gpu1.log 2>&1 &
run_one 2 2026 240 >> lane_v7bce_gpu2.log 2>&1 &
run_one 3 7 360    >> lane_v7bce_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_v7bce_gpu*.log | sort
n_ok=$(ls runs_cls/v7bce_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 5 ]; then touch DONE_v7bce; else touch FAIL_v7bce; fi
echo "== 트랙 B 5시드 완료 $(date) — metrics $n_ok/5 =="
