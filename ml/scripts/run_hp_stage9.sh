#!/usr/bin/env bash
# 3차 — v11x 를 시드 3개로 확정한다 (2026-09-29 09:10)
#
# 왜 이것인가
#   09-28 밤 대안 재측정이 10/10 끝났다. 시드 42 5조각 합산은
#     기준선 v26l 0.9459 · v8x 0.9415 · v11x 0.9502
#   v11x 가 목표선(0.95)에 닿았다. 그런데 확정할 수 없다 —
#     · 목표 초과폭 +0.0002 는 시드 σ(0.0010)의 5분의 1이다
#     · 기준선과의 조각별 짝 비교가 +0.0042 · 부호 3/5 로 판정규칙(⑩)상 동률이다
#     · 28차가 단일 측정 0.9503 을 보고했다가 시드 3개에서 0.9468 로 내려간 전례가 있다
#   요구사항 v2.3 B-6 의 시드 3개 조건을 채우는 것만이 이 값을 확정하거나 기각한다.
#
# 무엇을 하는가
#   hpc-v11x 의 f0~f4 에 시드 1337·2026 을 더한다. 10회 · 약 10시간.
#   config 의 seed 가 [1337, 2026] 이라 train_cls.py 한 번이 두 시드를 학습한다(회당 약 110분).
#   끝나면 기준선과 v11x 를 시드 3개로 같이 집계한다.
#
# 실행:
#   setsid nohup bash scripts/run_hp_stage9.sh >> /data/runs/stage3/hp9.log 2>&1 </dev/null &
# 확인:
#   cat /data/runs/stage3/hp9_status.txt
# 멈추기:
#   bash scripts/queue_stop.sh      (끝난 조각은 남고 queue_resume.sh 로 이어진다)

set -u

cd /data/fp_output || exit 1
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
STATE=/data/runs/stage3
STATUS=$STATE/hp9_status.txt
mkdir -p "$STATE"

# 폭주 방지용 안전판일 뿐이다. 마감으로 실험을 자르지 않는다 — 그래서 24시간 뒤로 둔다.
START_CUTOFF=$(date -d "2026-09-30 09:00" +%s)

current="시작 준비"
stamp() { date '+%m-%d %H:%M:%S'; }
say() { echo "$(stamp) $*"; }
done_n() { ls -1 $RUNS/hpc-v11x-f*/seed$1/eval_last/metrics.json 2>/dev/null | wc -l; }
write_status() {
    {
        echo "3차 — v11x 를 시드 3개로 확정 (09-29 09:10 지시)"
        echo "갱신 $(date '+%Y-%m-%d %H:%M:%S') · 폭주 방지 마감 $(date -d @$START_CUTOFF '+%m-%d %H:%M')"
        echo "현재: $current"
        echo "시드 42   $(done_n 42) / 5  (09-28 완료)"
        echo "시드 1337 $(done_n 1337) / 5"
        echo "시드 2026 $(done_n 2026) / 5"
    } > "$STATUS"
}

busy() { ps -eo args | awk '/train_cls\.py/ && !/awk/' | wc -l; }
prev_alive() { ps -eo args | awk '/run_hp_stage[78]\.sh/ && !/awk/' | wc -l; }

epochs_of() {   # $1 = config
    python3 -c "import sys,yaml;print(yaml.safe_load(open(sys.argv[1],encoding='utf-8'))['train']['epochs'])" "$1" 2>/dev/null
}

# 학습이 목표 에폭까지 갔는지. last.pt 존재만으로 판정하면 중간에 죽은 학습을
# 완주로 착각한다 (ultralytics 가 매 에폭 last.pt 를 덮는다)
trained() {   # $1 = 실행 디렉터리(seed 까지), $2 = 목표 에폭
    [ -f "$1/weights/last.pt" ] || return 1
    [ -f "$1/results.csv" ] || return 1
    local rows=$(($(wc -l < "$1/results.csv") - 1))
    [ "$rows" -ge "$2" ]
}

run_one() {   # $1 = config, $2 = exp id, $3 = seed
    local cfg="$1" id="$2" seed="$3" out="$RUNS/$2/seed$3"
    [ -f "$out/eval_last/metrics.json" ] && return 0
    [ -f "$cfg" ] || { say "$id(seed$seed) — config 가 없다"; return 1; }
    local want=$(epochs_of "$cfg")
    if ! trained "$out" "${want:-30}"; then
        if [ "$(date +%s)" -ge "$START_CUTOFF" ]; then
            say "$id(seed$seed) — 시작 마감을 넘겼다. 시작하지 않는다"; return 1
        fi
        if [ -f "$out/weights/last.pt" ]; then
            say "$id(seed$seed) — 덜 돈 학습이 있다(에폭 목표 $want 미달). 다시 돈다"
        fi
        local t0=$(date +%s)
        python3 src/train_cls.py --config "$cfg" >> "$STATE/hp_train.log" 2>&1 \
            || { say "$id(seed$seed) — FAIL(train)"; return 1; }
        say "$id(seed$seed) — 학습 끝 ($(( ($(date +%s) - t0) / 60 ))분)"
    fi
    python3 src/evaluate_cls.py --config "$cfg" --seed "$seed" --checkpoint last >> "$STATE/hp_eval.log" 2>&1 \
        || { say "$id(seed$seed) — FAIL(eval)"; return 1; }
    python3 - "$out/eval_last/metrics.json" "$id seed$seed" <<'PY'
import json, sys
m = json.load(open(sys.argv[1], encoding="utf-8"))
print("   %s → macro F1@0.80 %.4f · mAP %.4f · AUC %.4f · 에폭 %s" % (
    sys.argv[2], m["metrics"]["macro"]["f1@0.80"], m["metrics"]["map"],
    m["metrics"]["roc_auc_binary"], m["conditions"].get("epochs_ran")))
PY
    return 0
}

# ── 앞 큐가 남아 있으면 기다린다 ─────────────────────────────────────────
write_status
for _ in $(seq 1 288); do
    [ "$(prev_alive)" -eq 0 ] && [ "$(busy)" -eq 0 ] && break
    current="앞 큐 대기 — 앞 큐 $(prev_alive) · 학습 $(busy)"; write_status
    sleep 300
done
say "=== v11x 시드 추가 시작 (42:$(done_n 42)/5 · 1337:$(done_n 1337)/5 · 2026:$(done_n 2026)/5) ==="

python3 scripts/make_hp_configs.py --version 11 --scale x --clean --seeds "1337,2026" \
    >> "$STATE/hp9_configs.log" 2>&1 || { say "config 생성 실패"; exit 1; }

for f in 0 1 2 3 4; do
    cfg="experiments/configs/hpc-v11x-f${f}-seeds.yaml"
    for seed in 1337 2026; do
        current="hpc-v11x-f$f seed$seed"; write_status
        run_one "$cfg" "hpc-v11x-f$f" "$seed"
    done
done

# ── 집계 — 기준선과 v11x 를 시드 3개로 ───────────────────────────────────
current="집계"; write_status
say "--- 집계 (seed_summary · last.pt · 시드 42·1337·2026) ---"
{
    echo "집계 시각 $(date '+%Y-%m-%d %H:%M')"
    echo "깨끗한 조건(patience 0 · 30에폭 완주 · last.pt) · 5조각 합산 · 목표 0.95"
    for p in hp1 hpc-v11x; do
        echo
        echo "### $p"
        python3 scripts/seed_summary.py "$p" --checkpoint last --seeds 42,1337,2026 2>&1
    done
} > "$STATE/v11x_seed3_summary.txt"
cat "$STATE/v11x_seed3_summary.txt"

current="끝남"; write_status
say "=== v11x 시드 추가 끝 ==="
