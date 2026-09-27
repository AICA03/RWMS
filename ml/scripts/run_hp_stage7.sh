#!/usr/bin/env bash
# 2차 마무리 — 09-28 안에 끝나는 것만 (2026-09-28 00:59 지시)
#
# 계획 변경
#   ① 하이퍼파라미터는 병목이 아님이 확정됐다 — 선별 11후보 전부 기준선 미달.
#      동률인 l20 을 5조각으로 더 확인하는 것보다, 대안 모델을 깨끗한 조건에서
#      재는 쪽이 팀 논의에 쓸모가 크다. 그래서 l20 5조각(②)을 뺀다
#   ② 남은 질문은 하나다 — **깨끗한 조건에서 0.95 를 넘는 조건이 있는가**
#
# 순서 (앞 큐의 4단계 e45 f3·f4 가 끝난 뒤)
#   ③ 기준선 v26l 에 시드 1337·2026     10회 · 약 9.5시간  ← 목표 확정의 선결 조건
#   ④ v8x 를 깨끗한 조건으로 5조각        5회 · 약 4.8시간  ← 1차에서 best 2위·last 3위, 양쪽에서 견고
#   ⑤ v11x 를 깨끗한 조건으로 5조각       5회 · 약 4.8시간  ← last 2위이고 용락 F1 최고(0.8698)
#
# ⚠️ START_CUTOFF 뒤에는 새 학습을 시작하지 않는다 — 09-28 안에 끝내라는 지시다.
#    이미 돌고 있는 학습은 끝까지 간다.
#
# ⚠️ 재개 판정을 고쳤다 — 앞 큐들은 `weights/last.pt` 가 있으면 학습을 건너뛰었다.
#    ultralytics 는 매 에폭 last.pt 를 덮으므로, **학습을 중간에 죽이면 5에폭짜리
#    모델이 30에폭짜리로 취급돼 조용히 틀린 결과가 나온다.** 이제 results.csv 의
#    줄 수가 목표 에폭에 닿았는지로 판정한다.
#
# 실행:
#   setsid nohup bash scripts/run_hp_stage7.sh >> /data/runs/stage3/hp.log 2>&1 </dev/null &
# 확인:
#   cat /data/runs/stage3/hp7_status.txt

set -u

cd /data/fp_output || exit 1
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
STATE=/data/runs/stage3
STATUS=$STATE/hp7_status.txt
mkdir -p "$STATE"

START_CUTOFF=$(date -d "2026-09-28 21:00" +%s)
ALTERNATIVES="8x 11x"

current="앞 큐 대기"
stamp() { date '+%m-%d %H:%M:%S'; }
say() { echo "$(stamp) $*"; }
write_status() {
    {
        echo "2차 마무리 — 시드 3개 · 대안 조건 깨끗한 재측정 (09-28 안)"
        echo "갱신 $(date '+%Y-%m-%d %H:%M:%S') · 새 학습 시작 마감 $(date -d @$START_CUTOFF '+%m-%d %H:%M')"
        echo "현재: $current"
        echo "③ 기준선 시드추가: $(ls -1 $RUNS/hp1-f*/seed1337/eval_last/metrics.json 2>/dev/null | wc -l) + $(ls -1 $RUNS/hp1-f*/seed2026/eval_last/metrics.json 2>/dev/null | wc -l) / 5+5"
        echo "④⑤ 대안 깨끗한 재측정: $(ls -1 $RUNS/hpc-*/seed42/eval_last/metrics.json 2>/dev/null | wc -l) / 10"
    } > "$STATUS"
}

busy() { ps -eo args | awk '/train_cls\.py/ && !/awk/' | wc -l; }
prev_alive() { ps -eo args | awk '/run_hp_stage(23|5|6)\.sh/ && !/awk/' | wc -l; }

# 학습이 목표 에폭까지 갔는지. last.pt 존재만으로 판정하면 중간에 죽은 학습을
# 완주로 착각한다 (ultralytics 가 매 에폭 last.pt 를 덮는다)
trained() {   # $1 = 실행 디렉터리(seed 까지), $2 = 목표 에폭
    [ -f "$1/weights/last.pt" ] || return 1
    [ -f "$1/results.csv" ] || return 1
    local rows=$(($(wc -l < "$1/results.csv") - 1))
    [ "$rows" -ge "$2" ]
}

epochs_of() {   # $1 = config
    python3 -c "import sys,yaml;print(yaml.safe_load(open(sys.argv[1],encoding='utf-8'))['train']['epochs'])" "$1" 2>/dev/null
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

write_status
for _ in $(seq 1 288); do
    [ "$(prev_alive)" -eq 0 ] && [ "$(busy)" -eq 0 ] && break
    current="앞 큐(4단계) 대기 — 앞 큐 $(prev_alive) · 학습 $(busy)"; write_status
    sleep 300
done
say "=== 2차 마무리 시작 ==="

ver=$(sed -E 's/^g9-v([0-9]+)([nsmlx])$/\1/' "$STATE/hp_base.txt")
sc=$(sed -E 's/^g9-v([0-9]+)([nsmlx])$/\2/' "$STATE/hp_base.txt")

# ── ③ 기준선에 시드 1337·2026 ────────────────────────────────────────────
say "--- ③ 기준선 yolo${ver}${sc} 에 시드 1337·2026 ---"
python3 scripts/make_hp_configs.py --version "$ver" --scale "$sc" --clean --seeds "1337,2026" \
    >> "$STATE/hp7_configs.log" 2>&1
for f in 0 1 2 3 4; do
    src="experiments/configs/hpc-v${ver}${sc}-f${f}-seeds.yaml"
    dst="experiments/configs/hp1-f${f}-seeds.yaml"
    [ -f "$src" ] && sed "s/^  id: hpc-v${ver}${sc}-f${f}\$/  id: hp1-f${f}/" "$src" > "$dst"
    for seed in 1337 2026; do
        current="③ hp1-f$f seed$seed"; write_status
        run_one "$dst" "hp1-f$f" "$seed"
    done
done

# ── ④⑤ 대안 조건을 같은 깨끗한 조건으로 ─────────────────────────────────
for alt in $ALTERNATIVES; do
    aver=$(echo "$alt" | sed -E 's/^([0-9]+)([nsmlx])$/\1/')
    asc=$(echo "$alt" | sed -E 's/^([0-9]+)([nsmlx])$/\2/')
    say "--- 대안 yolo${aver}${asc} 깨끗한 조건 5조각 ---"
    python3 scripts/make_hp_configs.py --version "$aver" --scale "$asc" --clean \
        >> "$STATE/hp7_configs.log" 2>&1 || { say "$alt — config 생성 실패"; continue; }
    for f in 0 1 2 3 4; do
        id="hpc-v${aver}${asc}-f${f}"
        current="대안 $id"; write_status
        run_one "experiments/configs/$id.yaml" "$id" 42
    done
    write_status
done

current="끝남"; write_status
say "=== 2차 마무리 끝 ==="
