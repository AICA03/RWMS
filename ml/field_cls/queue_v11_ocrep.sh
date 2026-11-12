#!/usr/bin/env bash
# 데이터셋 622 · 811 × 과볼록 반복 ×4 · ×6 × 트랙 B(BCE, --multilabel) × 시드 42/1337/2026 = 12런
# (11/12 팀장 지시 "B만 실험 · 분할 622, 811 · 과볼록 증강은 4, 6")
# 26s · rectS 1120 · 30에폭 · ds_v11_{622,811}oc{4,6}(make_ocrep_v8c.py --src ds_v11_<분할> --mults 4 6 —
# 주 라벨 과볼록만 ×N, 나머지·val 동일). 레시피는 v8c 과볼록 반복(queue_v8c_ocrep.sh)과 같고 데이터만 다르다.
# 평가 --src: 그 분할의 검증셋(622 = 1,580장 · 811 = 1,205장). 811 검증 ⊂ 622 검증(포함 구조)이라 두 분할의 비교는
# 622 런의 preds.csv 에서 811 검증 1,205장만 다시 채점한다(rescore_preds.py). 811 런을 622 검증으로 평가하면 누설이다.
# 동적 워커 4개(flock 워크리스트): 4행 한 묶음 = 한 시드의 네 조건이라 첫 4런은 서로 다른 ds(train.cache 경합 방지)
# + 워커당 120초 시차. 완료 런 skip — 재시작 안전. 미시작 런을 빼려면 .v11ocrep_worklist 에서 그 행만 지운다.
#
#   (서버에서) cd /data/kdh/field_cls
#   setsid nohup bash queue_v11_ocrep.sh > queue_v11_ocrep.log 2>&1 < /dev/null &
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
PY=/data/venv/bin/python3
LIST=.v11ocrep_worklist
LOCK=.v11ocrep_worklist.lock

echo "v11(622·811) 과볼록 반복 B 12런 가동 중 ($(date '+%F %T') 시작) — 끝나기 전에 서버를 끄지 마세요 (김대호)" > RUNNING_v11_ocrep_DO_NOT_STOP.txt
rm -f DONE_v11_ocrep FAIL_v11_ocrep
for sp in 622 811; do
  $PY make_ocrep_v8c.py --src "ds_v11_$sp" --mults 4 6 || exit 1
done

cat > "$LIST" << 'EOF'
811 oc6 42
811 oc4 42
622 oc6 42
622 oc4 42
811 oc6 1337
811 oc4 1337
622 oc6 1337
622 oc4 1337
811 oc6 2026
811 oc4 2026
622 oc6 2026
622 oc4 2026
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
    sp=$1; oc=$2; seed=$3
    out="runs_cls/v11_${sp}_B${oc}_26s_1120rectS_s${seed}"
    if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
    echo "[$(date +%F' '%H:%M:%S)] gpu$g start $out"
    CUDA_VISIBLE_DEVICES=$g $PY train_field_cls.py --model yolo26s-cls.pt \
        --data "ds_v11_${sp}${oc}" --imgsz 1120 --rect 1493 1120 --multilabel \
        --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
      && CUDA_VISIBLE_DEVICES=$g $PY eval_field_cls.py --weights "$out/weights/last.pt" \
           --src dataset_v7c "dataset_v11add_$sp" --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 --multilabel \
           --out "$out/metrics.json" --preds "$out/preds.csv" \
      && echo "[$(date +%F' '%H:%M:%S)] gpu$g done  $out" || echo "[$(date +%F' '%H:%M:%S)] gpu$g FAIL  $out"
  done
}

touch "$LOCK"
worker 0 >> lane_v11ocrep_gpu0.log 2>&1 &
worker 1 >> lane_v11ocrep_gpu1.log 2>&1 &
worker 2 >> lane_v11ocrep_gpu2.log 2>&1 &
worker 3 >> lane_v11ocrep_gpu3.log 2>&1 &
wait
grep -h -E "done|FAIL" lane_v11ocrep_gpu*.log | sort
n_ok=$(ls runs_cls/v11_*_Boc[46]_26s_1120rectS_s*/metrics.json 2>/dev/null | wc -l)
if [ "$n_ok" -eq 12 ]; then touch DONE_v11_ocrep; else touch FAIL_v11_ocrep; fi
rm -f RUNNING_v11_ocrep_DO_NOT_STOP.txt
echo "== v11(622·811) 과볼록 반복 B 12런 완료 $(date) — metrics $n_ok/12 =="
