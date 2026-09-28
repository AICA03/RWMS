#!/usr/bin/env bash
# 2차 마무리 이어받기 — 대안 조건 10회를 5조각으로 온전히 채운다 (2026-09-28 17:30 지시)
#
# 왜 필요한가
#   run_hp_stage7.sh 의 START_CUTOFF 가 09-28 21:00 이다. 회당 58분으로 재면 v11x 는
#   f0·f1·f2 만 시작할 수 있고 f3·f4 가 마감에 걸려 건너뛰어진다.
#   scripts/seed_summary.py 는 5조각을 못 채운 시드를 평균에 넣지 않으므로, 그대로 두면
#   v11x 는 집계값이 아예 나오지 않는다 — 이미 쓴 3조각(약 3시간)이 버려진다.
#
# 무엇을 하는가
#   앞 큐(stage7) 가 끝나기를 기다린 뒤, hpc-v8x / hpc-v11x 의 f0~f4 중 결과가 없는
#   조각만 돌린다. 끝난 조각은 건너뛴다. 끝나면 대안 두 개와 기준선을 같이 집계한다.
#
# ⚠️ stage7 파일을 고치지 않는다 — 돌고 있는 bash 스크립트를 덮어쓰면 bash 가 저장된
#    오프셋으로 새 파일을 읽어 중간부터 깨진다 (09-27 에 실제로 겪었다). 새 파일로 이어 붙인다.
#
# 실행:
#   setsid nohup bash scripts/run_hp_stage8.sh >> /data/runs/stage3/hp8.log 2>&1 </dev/null &
# 확인:
#   cat /data/runs/stage3/hp8_status.txt

set -u

cd /data/fp_output || exit 1
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
STATE=/data/runs/stage3
STATUS=$STATE/hp8_status.txt
mkdir -p "$STATE"

# 남은 것은 최대 2회(약 2시간)다. 09-29 09:00 은 그 두 배 이상을 둔 안전판이며,
# 마감 때문에 조각이 잘리지 않게 하는 것이 이 큐의 목적이다.
START_CUTOFF=$(date -d "2026-09-29 09:00" +%s)
ALTERNATIVES="8x 11x"

current="앞 큐 대기"
stamp() { date '+%m-%d %H:%M:%S'; }
say() { echo "$(stamp) $*"; }
done_n() { ls -1 $RUNS/hpc-v$1-f*/seed42/eval_last/metrics.json 2>/dev/null | wc -l; }
write_status() {
    {
        echo "2차 마무리 이어받기 — 대안 조건 10회를 5조각으로 채운다 (09-28 17:30 지시)"
        echo "갱신 $(date '+%Y-%m-%d %H:%M:%S') · 새 학습 시작 마감 $(date -d @$START_CUTOFF '+%m-%d %H:%M')"
        echo "현재: $current"
        echo "v8x  $(done_n 8x) / 5"
        echo "v11x $(done_n 11x) / 5"
    } > "$STATUS"
}

busy() { ps -eo args | awk '/train_cls\.py/ && !/awk/' | wc -l; }
prev_alive() { ps -eo args | awk '/run_hp_stage7\.sh/ && !/awk/' | wc -l; }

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

# ── 앞 큐(stage7) 가 끝나기를 기다린다 ────────────────────────────────────
write_status
for _ in $(seq 1 288); do
    [ "$(prev_alive)" -eq 0 ] && [ "$(busy)" -eq 0 ] && break
    current="앞 큐(stage7) 대기 — 앞 큐 $(prev_alive) · 학습 $(busy)"; write_status
    sleep 300
done
say "=== 대안 조건 마무리 시작 (v8x $(done_n 8x)/5 · v11x $(done_n 11x)/5) ==="

# ── 대안 두 개를 5조각까지 채운다 ────────────────────────────────────────
for alt in $ALTERNATIVES; do
    aver=$(echo "$alt" | sed -E 's/^([0-9]+)([nsmlx])$/\1/')
    asc=$(echo "$alt" | sed -E 's/^([0-9]+)([nsmlx])$/\2/')
    say "--- 대안 yolo${aver}${asc} 남은 조각 ---"
    python3 scripts/make_hp_configs.py --version "$aver" --scale "$asc" --clean \
        >> "$STATE/hp8_configs.log" 2>&1 || { say "$alt — config 생성 실패"; continue; }
    for f in 0 1 2 3 4; do
        id="hpc-v${aver}${asc}-f${f}"
        current="$id"; write_status
        run_one "experiments/configs/$id.yaml" "$id" 42
    done
    write_status
done

# ── 집계 — 기준선과 대안 두 개를 같은 규칙으로 ────────────────────────────
current="집계"; write_status
say "--- 집계 (seed_summary · last.pt · 시드 42) ---"
{
    echo "집계 시각 $(date '+%Y-%m-%d %H:%M')"
    echo "깨끗한 조건(patience 0 · 30에폭 완주 · last.pt) · 시드 42 · 5조각 합산"
    for p in hp1 hpc-v8x hpc-v11x; do
        echo
        echo "### $p"
        python3 scripts/seed_summary.py "$p" --checkpoint last --seeds 42 2>&1
    done
} > "$STATE/alt_summary.txt"
cat "$STATE/alt_summary.txt"

current="끝남"; write_status
say "=== 대안 조건 마무리 끝 ==="
