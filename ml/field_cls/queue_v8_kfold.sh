#!/usr/bin/env bash
# v8 train 5-fold 라벨 스크리닝 학습 — {A softmax, B BCE} × fold 0~4 × 시드 42 = 10런 (11/9 팀장 승인)
# 각 fold 모델은 자기 홀드아웃 fold 를 학습에서 못 봄 → preds_ktrain 에서 홀드아웃 행만 모아
# "라벨 ≠ 모델 출력" 전수 독립 판정. 선행 1차 패널(queue_trainscreen) 완료 마커 대기 후 자동 발사.
# 26s · rectS 1120 · 30에폭 · 기본 하이퍼파라미터 · ds_v8f{0..4}(build_folds_ds.py).
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v8_kfold.sh > queue_v8_kfold.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
LIST=.kfold_worklist
LOCK=.kfold_worklist.lock

while [ ! -f DONE_trainscreen ] && [ ! -f FAIL_trainscreen ]; do sleep 60; done
echo "[$(date +%F' '%H:%M:%S)] 1차 패널 마커 확인($(ls DONE_trainscreen FAIL_trainscreen 2>/dev/null | tr '\n' ' ')) — k-fold 개시"
touch RUNNING_v8kfold_DO_NOT_STOP.txt
$PY build_folds_ds.py || exit 1

# 첫 4행 = 서로 다른 ds (train.cache 경합 방지), B 는 캐시 재사용
cat > "$LIST" << 'EOF'
A 0
A 1
A 2
A 3
A 4
B 0
B 1
B 2
B 3
B 4
EOF

pop() { flock "$LOCK" bash -c "head -n 1 '$LIST'; sed -i '1d' '$LIST'"; }

worker() {
  g=$1
  sleep $((g * 120))
  while :; do
    job=$(pop)
    [ -z "$job" ] && break
    set -- $job
    tr=$1; fd=$2
    ml=""
    [ "$tr" = "B" ] && ml="--multilabel"
    out="runs_cls/v8k${tr}_f${fd}_26s_1120rectS_s42"
    if [ -f "$out/metrics_ktrain.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%F' '%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY train_field_cls.py --model yolo26s-cls.pt \
        --data "ds_v8f$fd" --imgsz 1120 --rect 1493 1120 $ml \
        --epochs 30 --seed 42 --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src dataset_v7 --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 $ml \
           --out "$out/metrics_kval.json" --preds "$out/preds_kval.csv" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src dataset_v7 dataset_v8add --split train --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 $ml \
           --out "$out/metrics_ktrain.json" --preds "$out/preds_ktrain.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK"
worker 0 >> lane_kfold_gpu0.log 2>&1 &
worker 1 >> lane_kfold_gpu1.log 2>&1 &
worker 2 >> lane_kfold_gpu2.log 2>&1 &
worker 3 >> lane_kfold_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_kfold_gpu*.log | sort
n_ok=$(ls runs_cls/v8k[AB]_f*_26s_1120rectS_s42/metrics_ktrain.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 10 ]; then touch DONE_v8kfold; else touch FAIL_v8kfold; fi
rm -f RUNNING_v8kfold_DO_NOT_STOP.txt
echo "== v8 5-fold 10런 완료 $(date) — metrics_ktrain $n_ok/10 =="
