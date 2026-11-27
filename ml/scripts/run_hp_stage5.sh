#!/usr/bin/env bash
# 2차 이어가기 — GPU 가 노는 시간을 없앤다 (2026-09-27 지시)
#
# run_hp_stage23.sh 가 끝나면 이어받아 아래를 순서대로 돈다. **마감으로 중단하지 않는다.**
# 서버 09-28 07:00 은 팀 논의 시점이지 사용 종료가 아니다.
#
#   ① 시한 때문에 못 돈 선별 후보를 마저 돈다
#   ② 선별 2위를 5조각으로 확정한다 (1위는 stage23 이 이미 돈다)
#   ③ 1위 조건에 시드 1337·2026 을 5조각씩 더한다
#      → 요구사항 v2.3 B-6 의 "시드 3개 이상". 28차 목표 초과가 +0.0003 뿐이라
#        시드를 바꾸면 미달로 돌아설 수 있다. 이것이 「목표 달성」확정의 선결 조건이다
#   ④ 2위 조건에도 시드 1337·2026 을 더한다
#
# 앞 큐 파일을 덮어쓰지 않으려고 별도 파일로 만들었다 — 실행 중인 bash 스크립트를 교체하면
# bash 가 저장된 오프셋으로 새 파일을 읽어 중간부터 깨진다 (09-27 실제로 겪었다).
#
# 실행:
#   setsid nohup bash scripts/run_hp_stage5.sh >> /data/runs/stage3/hp.log 2>&1 </dev/null &
# 확인:
#   cat /data/runs/stage3/hp5_status.txt

set -u

cd /data/fp_output || exit 1
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
STATE=/data/runs/stage3
STATUS=$STATE/hp5_status.txt
mkdir -p "$STATE"

ALL_CANDIDATES="cos cos20 l20 l05 e45 nowarm sgd wd2 wd0 b64 musgd"
EXTRA_SEEDS="1337,2026"

current="앞 큐 대기"
stamp() { date '+%m-%d %H:%M:%S'; }
say() { echo "$(stamp) $*"; }
write_status() {
    {
        echo "2차 이어가기 — 선별 잔여 · 2위 확정 · 시드 3개"
        echo "갱신 $(date '+%Y-%m-%d %H:%M:%S')"
        echo "현재: $current"
        echo "선별 결과: $(ls -1d $RUNS/hp[23]-*-f0/seed42/eval_last 2>/dev/null | wc -l) / 11"
        echo "4단계(시드42): $(ls -1 $RUNS/hp4-*/seed42/eval_last/metrics.json 2>/dev/null | wc -l)"
        echo "시드 추가: $(ls -1 $RUNS/hp4-*/seed1337/eval_last/metrics.json 2>/dev/null | wc -l) + $(ls -1 $RUNS/hp4-*/seed2026/eval_last/metrics.json 2>/dev/null | wc -l)"
    } > "$STATUS"
}

busy() { ps -eo args | awk '/train_cls\.py/ && !/awk/' | wc -l; }
prev_alive() { ps -eo args | awk '/run_hp_stage23\.sh/ && !/awk/' | wc -l; }

# config 경로 — 선별 후보는 단계에 따라 hp2/hp3 로 갈린다
cfg_of() {
    case "$1" in
        e45 | wd0 | wd2 | b64) echo "experiments/configs/hp3-$1-f0.yaml" ;;
        *) echo "experiments/configs/hp2-$1-f0.yaml" ;;
    esac
}
id_of() {
    case "$1" in
        e45 | wd0 | wd2 | b64) echo "hp3-$1-f0" ;;
        *) echo "hp2-$1-f0" ;;
    esac
}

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

# ── 앞 큐가 끝날 때까지 기다린다 ─────────────────────────────────────────
write_status
for _ in $(seq 1 720); do   # 최대 60시간
    [ "$(prev_alive)" -eq 0 ] && [ "$(busy)" -eq 0 ] && break
    current="앞 큐 대기 (stage23 $(prev_alive) · 학습 $(busy))"; write_status
    sleep 300
done
say "=== 이어가기 시작 ==="

base_file=$STATE/hp_base.txt
ver=$(sed -E 's/^g9-v([0-9]+)([nsmlx])$/\1/' "$base_file")
sc=$(sed -E 's/^g9-v([0-9]+)([nsmlx])$/\2/' "$base_file")
say "기준 모델 yolo${ver}${sc}-cls"

# ── ① 못 돈 선별 후보를 마저 돈다 (시한 없음) ────────────────────────────
for name in $ALL_CANDIDATES; do
    id=$(id_of "$name")
    [ -f "$RUNS/$id/seed42/eval_last/metrics.json" ] && continue
    current="선별 잔여 $name"; write_status
    say "$id — 시작 (앞 큐가 시한으로 못 돈 것)"
    run_one "$(cfg_of "$name")" "$id" 42
    write_status
done

say "=== 선별 순위 ==="
python3 scripts/hp_rank.py

# ── ②③④ 확정과 시드 추가 ────────────────────────────────────────────────
top2=$(python3 scripts/hp_rank.py --top 2)
first=$(echo "$top2" | awk '{print $1}')
second=$(echo "$top2" | awk '{print $2}')
say "선별 1위 $first · 2위 ${second:-없음}"

promote() {   # $1 = 후보 이름, $2 = 시드 목록
    local name="$1" seeds="$2"
    [ -z "$name" ] && return 0
    python3 scripts/make_hp_configs.py --version "$ver" --scale "$sc" \
        --promote "$name" --seeds "$seeds" >> "$STATE/hp5_configs.log" 2>&1 \
        || { say "$name — config 생성 실패"; return 1; }
    local suffix=""
    [ "$seeds" != "42" ] && suffix="-seeds"
    for f in 0 1 2 3 4; do
        for seed in $(echo "$seeds" | tr ',' ' '); do
            current="확정 hp4-$name-f$f seed$seed"; write_status
            run_one "experiments/configs/hp4-$name-f${f}${suffix}.yaml" "hp4-$name-f$f" "$seed"
        done
    done
    write_status
}

# 앞 큐가 시한(HARD_UNTIL)으로 1위의 조각을 덜 돌았을 수 있다. 빠진 것만 채운다
say "--- ①' 1위 조건 5조각 빠진 것 채우기 (시드 42) ---"
promote "$first" "42"

say "--- ② 2위 조건을 5조각으로 (시드 42) ---"
promote "$second" "42"

say "--- ③ 1위 조건에 시드 $EXTRA_SEEDS 추가 ---"
promote "$first" "$EXTRA_SEEDS"

say "--- ④ 2위 조건에 시드 $EXTRA_SEEDS 추가 ---"
promote "$second" "$EXTRA_SEEDS"

current="끝남"; write_status
say "=== 이어가기 끝 — GPU 가 비었다. 다음 후보를 넣을 것 ==="
