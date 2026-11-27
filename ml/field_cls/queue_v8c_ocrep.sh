#!/usr/bin/env bash
# v8c 과볼록 반복 추출 — 배수 {2,4,6,8} × {A softmax, B BCE(--multilabel)} × 시드 42/1337/2026 = 24런
# (11/11 팀장 지시 "과볼록 클래스 증강 — 반복 추출 2·4·6·8배")
# 26s · rectS 1120 · 30에폭 · ds_v8coc{2,4,6,8}(make_ocrep_v8c.py — 주 라벨 과볼록만 ×N, 나머지·val 동일).
# ×1 대조군은 v8c A/B 기준선 6런 재사용(같은 레시피·같은 val). 평가 --src dataset_v7c(val 820).
# 동적 워커 4개(flock 워크리스트, queue_v8ab_ratio.sh 와 같은 방식): 4행 한 묶음 = 한 트랙·시드의 네 배수라
# 첫 4런은 서로 다른 ds(train.cache 경합 방지) + 워커당 120초 시차. 완료 런 skip — 재시작 안전.
# 아직 시작 안 한 런을 빼려면 .v8cocrep_worklist 에서 그 행만 지운다(도는 런은 건드리지 않는다).
# 순서 = A 전부 → B 전부 (11/12 00:21 팀장 지시. 11/11 22:15 발사 때는 트랙 교대 순이었고, 서버에서는
# 미시작 20행만 잠금을 잡고 재배열했다 — 가동 중인 서버 사본은 덮어쓰지 않는다).
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v8c_ocrep.sh > queue_v8c_ocrep.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
SRCS=/data/kdh/field_cls/dataset_v7c
LIST=.v8cocrep_worklist
LOCK=.v8cocrep_worklist.lock

echo "v8c 과볼록 반복 24런 가동 중 ($(date '+%F %T') 시작) — 끝나기 전에 서버를 끄지 마세요 (김대호)" > RUNNING_v8c_ocrep_DO_NOT_STOP.txt
rm -f DONE_v8c_ocrep FAIL_v8c_ocrep
$PY make_ocrep_v8c.py || exit 1

cat > "$LIST" << 'EOF'
oc8 A 42
oc6 A 42
oc4 A 42
oc2 A 42
oc8 A 1337
oc6 A 1337
oc4 A 1337
oc2 A 1337
oc8 A 2026
oc6 A 2026
oc4 A 2026
oc2 A 2026
oc8 B 42
oc6 B 42
oc4 B 42
oc2 B 42
oc8 B 1337
oc6 B 1337
oc4 B 1337
oc2 B 1337
oc8 B 2026
oc6 B 2026
oc4 B 2026
oc2 B 2026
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
    oc=$1; tr=$2; seed=$3
    ml=""
    [ "$tr" = "B" ] && ml="--multilabel"
    out="runs_cls/v8c${tr}${oc}_26s_1120rectS_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%F' '%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY train_field_cls.py --model yolo26s-cls.pt \
        --data "ds_v8c$oc" --imgsz 1120 --rect 1493 1120 $ml \
        --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src "$SRCS" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 $ml \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK"
worker 0 >> lane_v8cocrep_gpu0.log 2>&1 &
worker 1 >> lane_v8cocrep_gpu1.log 2>&1 &
worker 2 >> lane_v8cocrep_gpu2.log 2>&1 &
worker 3 >> lane_v8cocrep_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_v8cocrep_gpu*.log | sort
n_ok=$(ls runs_cls/v8c[AB]oc[2468]_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 24 ]; then touch DONE_v8c_ocrep; else touch FAIL_v8c_ocrep; fi
rm -f RUNNING_v8c_ocrep_DO_NOT_STOP.txt
echo "== v8c 과볼록 반복 24런 완료 $(date) — metrics $n_ok/24 =="
