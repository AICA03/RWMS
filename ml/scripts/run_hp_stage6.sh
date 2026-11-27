#!/usr/bin/env bash
# 2차 이어가기 (개정) — "0.95 를 정말 넘는가"에 남은 GPU 시간을 쓴다
#
# 왜 계획을 바꿨나 (2026-09-27 23:10)
#   ① 선별 11후보가 전부 기준선을 못 넘었다. 최고 +0.0006(잡음), 최악 -0.0675.
#      하이퍼파라미터는 병목이 아니다. 동률인 변형에 시드를 더할 가치가 낮다
#   ② 더 급한 문제가 드러났다 — 체크포인트 선택 잡음을 없앤 깨끗한 값이
#      0.9459 로 목표 0.95 에 0.0041 모자란다. 1차가 보고한 0.9503 은
#      patience 10 + best.pt 조합에서 나온 값이다
#
# 그래서 순서를 이렇게 둔다
#   ② l20 을 5조각으로 (HP 결론을 판정 규칙대로 마무리 · 5회)
#   ③ 기준선(HP 변경 없음)에 시드 1337·2026 (목표 확정 · 10회)
#   ④ 1차 상위 대안 4조건을 같은 깨끗한 조건으로 5조각 (깨끗한 순위 · 20회)
#      v8x · v11l · v26s · v8s — 1차에서 승자와 동률이었던 것들이다
#
# **마감으로 중단하지 않는다.** 서버 09-28 07:00 은 팀 논의 시점이지 사용 종료가 아니다.
#
# 실행:
#   setsid nohup bash scripts/run_hp_stage6.sh >> /data/runs/stage3/hp.log 2>&1 </dev/null &
# 확인:
#   cat /data/runs/stage3/hp6_status.txt

set -u

cd /data/fp_output || exit 1
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
STATE=/data/runs/stage3
STATUS=$STATE/hp6_status.txt
mkdir -p "$STATE"

EXTRA_SEEDS="1337,2026"
ALTERNATIVES="8x 11l 26s 8s"     # 1차에서 승자와 동률이었던 상위 조건들

current="앞 큐 대기"
stamp() { date '+%m-%d %H:%M:%S'; }
say() { echo "$(stamp) $*"; }
write_status() {
    {
        echo "2차 이어가기(개정) — l20 확정 · 시드 3개 · 깨끗한 순위"
        echo "갱신 $(date '+%Y-%m-%d %H:%M:%S')"
        echo "현재: $current"
        echo "4단계(시드42): $(ls -1 $RUNS/hp4-*/seed42/eval_last/metrics.json 2>/dev/null | wc -l)"
        echo "기준선 시드추가: $(ls -1 $RUNS/hp1-f*/seed1337/eval_last/metrics.json 2>/dev/null | wc -l) + $(ls -1 $RUNS/hp1-f*/seed2026/eval_last/metrics.json 2>/dev/null | wc -l) / 5+5"
        echo "깨끗한 재측정: $(ls -1 $RUNS/hpc-*/seed42/eval_last/metrics.json 2>/dev/null | wc -l) / 20"
    } > "$STATUS"
}

busy() { ps -eo args | awk '/train_cls\.py/ && !/awk/' | wc -l; }
prev_alive() { ps -eo args | awk '/run_hp_stage(23|5)\.sh/ && !/awk/' | wc -l; }

run_one() {   # $1 = config, $2 = exp id, $3 = seed
    local cfg="$1" id="$2" seed="$3" out="$RUNS/$2/seed$3"
    [ -f "$out/eval_last/metrics.json" ] && return 0
    if [ ! -f "$cfg" ]; then say "$id(seed$seed) — config 가 없다"; return 1; fi
    if [ ! -f "$out/weights/last.pt" ]; then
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
for _ in $(seq 1 720); do
    [ "$(prev_alive)" -eq 0 ] && [ "$(busy)" -eq 0 ] && break
    current="앞 큐 대기 (앞 큐 $(prev_alive) · 학습 $(busy))"; write_status
    sleep 300
done
say "=== 이어가기(개정) 시작 ==="

ver=$(sed -E 's/^g9-v([0-9]+)([nsmlx])$/\1/' "$STATE/hp_base.txt")
sc=$(sed -E 's/^g9-v([0-9]+)([nsmlx])$/\2/' "$STATE/hp_base.txt")

# ── ② 선별 2위(l20)를 5조각으로 — HP 결론을 판정 규칙대로 마무리 ──────────
say "--- ② 선별 2위를 5조각으로 ---"
second=$(python3 scripts/hp_rank.py --top 2 | awk '{print $2}')
if [ -n "$second" ]; then
    python3 scripts/make_hp_configs.py --version "$ver" --scale "$sc" --promote "$second" \
        >> "$STATE/hp6_configs.log" 2>&1
    for f in 0 1 2 3 4; do
        current="② hp4-$second-f$f"; write_status
        run_one "experiments/configs/hp4-$second-f$f.yaml" "hp4-$second-f$f" 42
    done
fi

# ── ③ 기준선(HP 변경 없음)에 시드 1337·2026 — 목표 확정의 선결 조건 ───────
say "--- ③ 기준선 hp1 에 시드 $EXTRA_SEEDS ---"
python3 scripts/make_hp_configs.py --version "$ver" --scale "$sc" --stage 1 \
    --clean --seeds "$EXTRA_SEEDS" >> "$STATE/hp6_configs.log" 2>&1
# hp1 과 같은 조건이므로 exp.id 를 hp1-f<k> 로 맞춘다
for f in 0 1 2 3 4; do
    src="experiments/configs/hpc-v${ver}${sc}-f${f}-seeds.yaml"
    dst="experiments/configs/hp1-f${f}-seeds.yaml"
    [ -f "$src" ] && sed "s/^  id: hpc-v${ver}${sc}-f${f}$/  id: hp1-f${f}/" "$src" > "$dst"
    for seed in 1337 2026; do
        current="③ hp1-f$f seed$seed"; write_status
        run_one "$dst" "hp1-f$f" "$seed"
    done
done

# ── ④ 1차 상위 대안 4조건을 같은 깨끗한 조건으로 5조각 ────────────────────
say "--- ④ 상위 대안 조건 깨끗한 재측정 ($ALTERNATIVES) ---"
for alt in $ALTERNATIVES; do
    aver=$(echo "$alt" | sed -E 's/^([0-9]+)([nsmlx])$/\1/')
    asc=$(echo "$alt" | sed -E 's/^([0-9]+)([nsmlx])$/\2/')
    python3 scripts/make_hp_configs.py --version "$aver" --scale "$asc" --clean \
        >> "$STATE/hp6_configs.log" 2>&1 || { say "$alt — config 생성 실패"; continue; }
    for f in 0 1 2 3 4; do
        id="hpc-v${aver}${asc}-f${f}"
        current="④ $id"; write_status
        run_one "experiments/configs/$id.yaml" "$id" 42
    done
    write_status
done

current="끝남"; write_status
say "=== 끝 — GPU 가 비었다. 다음 후보를 넣을 것 ==="
