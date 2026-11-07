#!/usr/bin/env bash
# v8 A/B 비율 실험 — 정상 비율 {70,60,50,40}% × {A softmax, B BCE(--multilabel)} × 시드 42/1337/2026 = 24런
# (11/8 팀장 승인 "정상 비율 70·60·50·40, A/B 각각, 결함 데이터는 수정하지 않는다")
# 26s · rectS 1120 · 30에폭 · ds_v8bal{40,50,60,70}(make_balance_v8.py — 결함 1,556 고정·정상만 서브샘플).
# 기준선(전부 77.4%)은 v8 A/B 6런 재사용(같은 레시피·같은 val). 평가 --src dataset_v7(val 825 바이트 동일).
# 동적 워커 4개(flock 워크리스트): 첫 4런은 서로 다른 ds(train.cache 경합 방지) + 워커당 120초 시차,
# 이후 긴 런(bal70)부터. 완료 런 skip — 재시작 안전. 평가 --batch 8 (+B 는 --multilabel).
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v8ab_ratio.sh > queue_v8ab_ratio.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
SRCS=/data/kdh/field_cls/dataset_v7
LIST=.v8ratio_worklist
LOCK=.v8ratio_worklist.lock

touch RUNNING_v8ab_ratio_DO_NOT_STOP.txt
$PY make_balance_v8.py || exit 1

# 첫 4행 = 서로 다른 ds (워커 4개가 동시에 집어도 cache 경합 없음), 이후 긴 런부터
cat > "$LIST" << 'EOF'
bal70 A 42
bal60 A 42
bal50 A 42
bal40 A 42
bal70 A 1337
bal70 A 2026
bal70 B 42
bal70 B 1337
bal70 B 2026
bal60 A 1337
bal60 A 2026
bal60 B 42
bal60 B 1337
bal60 B 2026
bal50 A 1337
bal50 A 2026
bal50 B 42
bal50 B 1337
bal50 B 2026
bal40 A 1337
bal40 A 2026
bal40 B 42
bal40 B 1337
bal40 B 2026
EOF

pop() {  # 작업 하나 원자적으로 꺼내기 (빈 목록이면 빈 문자열)
  flock "$LOCK" bash -c "head -n 1 '$LIST'; sed -i '1d' '$LIST'"
}

worker() {  # $1 = GPU
  g=$1
  sleep $((g * 120))  # 첫 집기 시차 (cache 경합 방지 보조)
  while :; do
    job=$(pop)
    [ -z "$job" ] && break
    set -- $job
    bal=$1; tr=$2; seed=$3
    ml=""
    [ "$tr" = "B" ] && ml="--multilabel"
    out="runs_cls/v8${tr}${bal}_26s_1120rectS_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%F' '%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY train_field_cls.py --model yolo26s-cls.pt \
        --data "ds_v8$bal" --imgsz 1120 --rect 1493 1120 $ml \
        --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 $ml \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK"
worker 0 >> lane_v8ratio_gpu0.log 2>&1 &
worker 1 >> lane_v8ratio_gpu1.log 2>&1 &
worker 2 >> lane_v8ratio_gpu2.log 2>&1 &
worker 3 >> lane_v8ratio_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_v8ratio_gpu*.log | sort
n_ok=$(ls runs_cls/v8[AB]bal*_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 24 ]; then touch DONE_v8ab_ratio; else touch FAIL_v8ab_ratio; fi
rm -f RUNNING_v8ab_ratio_DO_NOT_STOP.txt
echo "== v8 A/B 비율 24런 완료 $(date) — metrics $n_ok/24 =="
