#!/usr/bin/env bash
# v8 기준선 A/B — ds_v8(2~8차, train 6,896 = v7 + 8차 전량 편입 · 11/6 팀장 승인) · 26s · rectS 1120 · 30에폭
# A = softmax(현행) · B = --multilabel(BCE) × 시드 42/1337/2026 = 6런, L4×4 4레인.
# 평가 --src 는 dataset_v7(val 825 — v8과 바이트 동일)라 v7 트랙 A/B 결과와 같은 평가셋.
# 캐시 경합은 사전 게이트(1에폭)가 train.cache 선굽기 + 120초 시차(관행). 재시작 안전(metrics.json skip).
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v8_ab.sh > queue_v8ab.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
SRCS=/data/kdh/field_cls/dataset_v7

run_one() {  # $1=GPU  $2=트랙(A|B)  $3=시드  $4=시작지연(초)
  sleep "$4"
  ml=""
  [ "$2" = "B" ] && ml="--multilabel"
  out="runs_cls/v8$2_26s_1120rectS_s$3"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; return; fi
  echo "[$(date +%F' '%H:%M:%S)] gpu$1 start $out"
  CUDA_VISIBLE_DEVICES=$1 $PY train_field_cls.py --model yolo26s-cls.pt \
      --data ds_v8 --imgsz 1120 --rect 1493 1120 $ml \
      --epochs 30 --seed "$3" --device 0 --workers 4 --out "$out" \
    && CUDA_VISIBLE_DEVICES=$1 $PY eval_field_cls.py --weights "$out/weights/last.pt" \
         --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 $ml \
         --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%F' '%H:%M:%S)] gpu$1 done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$1 FAIL  $out"
}

lane0() { run_one 0 A 42 0;    run_one 0 B 1337 0; }
lane1() { run_one 1 A 1337 120; run_one 1 B 2026 0; }
lane0           >> lane_v8ab_gpu0.log 2>&1 &
lane1           >> lane_v8ab_gpu1.log 2>&1 &
run_one 2 A 2026 240 >> lane_v8ab_gpu2.log 2>&1 &
run_one 3 B 42   360 >> lane_v8ab_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_v8ab_gpu*.log | sort
n_ok=$(ls runs_cls/v8[AB]_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 6 ]; then touch DONE_v8ab; else touch FAIL_v8ab; fi
rm -f RUNNING_v8ab_DO_NOT_STOP.txt
echo "== v8 A/B 기준선 6런 완료 $(date) — metrics $n_ok/6 =="
