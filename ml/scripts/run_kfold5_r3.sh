#!/bin/bash
# R3(448²) — 해상도 곡선 상단. "더 키우면 계속 오르는가"에 답한다.
#
# 09-20 22:31 에 파드가 재생성되면서 첫 시도가 죽었다(r3-f0-prepare 직후).
# 그래서 **이미 끝난 조각은 건너뛴다.** 다시 죽어도 이어서 돌 수 있다.
#   판단 기준 — seed42/metrics.json 이 있으면 그 조각은 끝난 것이다.
set -u
PIPE=/data/fp_output; WORK=/data/runs/stage3
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset
STATUS=$WORK/kfold_r3_status.txt
note() { echo "[$(date '+%F %T')] $*" | tee -a "$STATUS"; }
step() { local n="$1"; shift; note "START $n"; local t=$(date +%s)
  if "$@" >> "$WORK/r3_${n}.log" 2>&1; then note "OK    $n ($(( $(date +%s) - t ))초)"
  else note "FAIL  $n ($(( $(date +%s) - t ))초)"; fi; }

cd "$PIPE" || exit 1

# ⓪ 환경이 준비될 때까지 기다린다.
#    파드가 재생성되면 자동 복구(init.sh)가 패키지를 다시 깐다. 그 전에 큐를 던지면
#    전부 "No module named yaml" 로 0초 만에 실패한다 — 09-21 11:52 에 실제로 그랬고
#    3시간 반을 흘려보냈다. 로그에는 FAIL 이 찍히지만 원인이 큐가 아니라 환경이다.
for i in $(seq 1 60); do
  if python3 -c 'import yaml, torch, ultralytics' 2>/dev/null; then
    note "환경 준비됨 (${i}회 확인)"; break
  fi
  [ "$i" = 60 ] && { note "FAIL 환경이 30분 안에 준비되지 않았다 — 중단"; exit 1; }
  sleep 30
done

note "R3 시작/재개 — GPU $(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader)"

# ① 먼저 workers 가 결과를 바꾸는지 검증한다.
#    448² 는 배치 128·workers 4 에서 컨테이너 RAM 24GiB 를 넘겨 파드를 죽인다(09-21 실측 99%).
#    배치는 학습률을 다시 잡으므로 못 건드리고, workers 를 4 -> 2 로 낮췄다.
#    workers 가 결과에 영향이 없다는 것은 **가정**이므로, 싼 조건(R0 160²)에서 확인한다.
#    이미 돌아간 kfold5r0-f0 와 workers 만 다르다. 다르면 R3 결과도 못 쓴다.
if [ ! -f /data/runs/fp_output/probe-r0-w2/seed42/metrics.json ]; then
  step "verify-workers-train" python3 src/train_cls.py    --config experiments/configs/probe-r0-w2.yaml
  step "verify-workers-eval"  python3 src/evaluate_cls.py --config experiments/configs/probe-r0-w2.yaml
fi
python3 - <<'PY' | tee -a "$STATUS"
import json
from pathlib import Path
a=Path('/data/runs/fp_output/kfold5r0-f0/seed42/metrics.json')
b=Path('/data/runs/fp_output/probe-r0-w2/seed42/metrics.json')
if a.exists() and b.exists():
    x,y=[json.loads(p.read_text(encoding='utf-8'))['metrics'] for p in (a,b)]
    same = x['map']==y['map'] and x['macro']==y['macro']
    print('[워커 검증] workers4 mAP %.6f · workers2 mAP %.6f · 동일 %s'%(x['map'],y['map'],same))
    if not same:
        print('[워커 검증] **다르다. R3 결과 해석에 이 사실을 반드시 붙인다.**')
else:
    print('[워커 검증] 파일이 없어 대조 못 함')
PY
for k in 0 1 2 3 4; do
  if [ -f "/data/runs/fp_output/kfold5r3-f$k/seed42/metrics.json" ]; then
    note "SKIP  f$k (이미 끝남)"; continue
  fi
  cfg=experiments/configs/kfold5r3-f$k.yaml
  step "f$k-prepare" python3 src/prepare_cls.py  --config "$cfg"
  step "f$k-train"   python3 src/train_cls.py    --config "$cfg"
  step "f$k-eval"    python3 src/evaluate_cls.py --config "$cfg"
done
note "R3 끝"
