#!/usr/bin/env bash
# v8c 기준선 A/B — ds_v8c(manifests_v8c = v8 분할 동결 + 라벨 재검 정정 반영, train 6,842 · val 820) · 26s · rectS 1120 · 30에폭
# A = softmax(현행) · B = --multilabel(BCE) × 시드 42/1337/2026 = 6런, L4×4 4레인.
# 레시피는 v8 기준선(queue_v8_ab.sh)과 완전히 같고 데이터 라벨만 다르다 — 정정 효과를 같은 조건으로 본다.
# 평가 --src 는 dataset_v7c(dataset_v7 이미지 + v8c 라벨 매니페스트 — make_roots_v8c.py, val 820).
# 캐시 경합: 레인 0 이 train.cache 를 굽고 나머지는 120초 시차로 뒤따른다. 재시작 안전(metrics.json skip).
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v8c_ab.sh > queue_v8cab.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
SRCS=/data/kdh/field_cls/dataset_v7c
echo "v8c A/B 6런 가동 중 ($(date '+%F %T') 시작) — 끝나기 전에 서버를 끄지 마세요 (김대호)" > RUNNING_v8cab_DO_NOT_STOP.txt
rm -f DONE_v8cab FAIL_v8cab

run_one() {  # $1=GPU  $2=트랙(A|B)  $3=시드  $4=시작지연(초)
  sleep "$4"
  ml=""
  [ "$2" = "B" ] && ml="--multilabel"
  out="runs_cls/v8c$2_26s_1120rectS_s$3"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; return; fi
  echo "[$(date +%F' '%H:%M:%S)] gpu$1 start $out"
  CUDA_VISIBLE_DEVICES=$1 $PY train_field_cls.py --model yolo26s-cls.pt \
      --data ds_v8c --imgsz 1120 --rect 1493 1120 $ml \
      --epochs 30 --seed "$3" --device 0 --workers 4 --out "$out" \
    && CUDA_VISIBLE_DEVICES=$1 $PY eval_field_cls.py --weights "$out/weights/last.pt" \
         --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 $ml \
         --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%F' '%H:%M:%S)] gpu$1 done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$1 FAIL  $out"
}

lane0() { run_one 0 A 42 0;    run_one 0 B 1337 0; }
lane1() { run_one 1 A 1337 120; run_one 1 B 2026 0; }
lane0           >> lane_v8cab_gpu0.log 2>&1 &
lane1           >> lane_v8cab_gpu1.log 2>&1 &
run_one 2 A 2026 240 >> lane_v8cab_gpu2.log 2>&1 &
run_one 3 B 42   360 >> lane_v8cab_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_v8cab_gpu*.log | sort
n_ok=$(ls runs_cls/v8c[AB]_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 6 ]; then touch DONE_v8cab; else touch FAIL_v8cab; fi
rm -f RUNNING_v8cab_DO_NOT_STOP.txt
echo "== v8c A/B 기준선 6런 완료 $(date) — metrics $n_ok/6 =="
