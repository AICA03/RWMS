#!/usr/bin/env bash
# 2차 뒷부분 — 2·3단계 선별(조각 0) → 4단계 확정(5조각)
#
# 마감이 있다. 서버는 2026-09-28 07:00 까지다. 그래서 두 개의 시한을 둔다.
#   SCREEN_UNTIL  이 시각을 넘기면 선별을 멈추고 확정으로 넘어간다
#   HARD_UNTIL    이 시각 뒤에는 새 학습을 시작하지 않는다 (반쯤 끝난 런을 남기지 않는다)
#
# 후보 순서는 기대값 순이다 — 중간에 잘려도 볼 값이 큰 것이 먼저 끝나 있게 한다.
# 선별은 판정이 아니다. 조각 0 하나이므로 후보를 줄이는 데만 쓰고,
# 채택은 4단계 5조각에서 `평균차이 > 0.015` + `부호 5/5` 로만 한다.
#
# 실행:
#   setsid nohup bash scripts/run_hp_stage23.sh >> /data/runs/stage3/hp.log 2>&1 </dev/null &
# 확인:
#   cat /data/runs/stage3/hp23_status.txt

set -u

cd /data/fp_output || exit 1
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
STATE=/data/runs/stage3
STATUS=$STATE/hp23_status.txt
mkdir -p "$STATE"

SCREEN_UNTIL=$(date -d "2026-09-27 22:30" +%s)
HARD_UNTIL=$(date -d "2026-09-28 05:30" +%s)

# 기대값 순. cos 계열이 1순위 — 1단계에서 종료를 30에폭으로 고정했으므로
# "끝을 향해 학습률을 줄인다"가 비로소 의미를 갖는다.
ORDER="cos cos20 l20 l05 e45 nowarm sgd wd2 wd0 b64 musgd"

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

current="시작"
done_list=""
skipped_list=""
stamp() { date '+%m-%d %H:%M:%S'; }
say() { echo "$(stamp) $*"; }
write_status() {
    {
        echo "2차 2·3단계 선별 → 4단계 확정"
        echo "갱신 $(date '+%Y-%m-%d %H:%M:%S')"
        echo "선별 시한 $(date -d @$SCREEN_UNTIL '+%m-%d %H:%M') · 학습 시작 마감 $(date -d @$HARD_UNTIL '+%m-%d %H:%M')"
        echo "현재: $current"
        echo "선별 끝난 것:$done_list"
        [ -n "$skipped_list" ] && echo "시한으로 못 돌린 것:$skipped_list"
        echo "4단계 결과: $(ls -1 $RUNS/hp4-*/seed42/eval_last/metrics.json 2>/dev/null | wc -l) / 5"
    } > "$STATUS"
}

run_one() {   # $1 = config 경로, $2 = exp id
    local cfg="$1" id="$2" out="$RUNS/$2/seed42"
    [ -f "$out/eval_last/metrics.json" ] && return 0
    if [ ! -f "$out/weights/last.pt" ]; then
        local t0=$(date +%s)
        python3 src/train_cls.py --config "$cfg" >> "$STATE/hp_train.log" 2>&1 || { say "$id — FAIL(train)"; return 1; }
        say "$id — 학습 끝 ($(( ($(date +%s) - t0) / 60 ))분)"
    fi
    python3 src/evaluate_cls.py --config "$cfg" --seed 42 --checkpoint last >> "$STATE/hp_eval.log" 2>&1 \
        || { say "$id — FAIL(eval)"; return 1; }
    python3 - "$out/eval_last/metrics.json" "$id" <<'PY'
import json, sys
m = json.load(open(sys.argv[1], encoding="utf-8"))
print("   %s → macro F1@0.80 %.4f · mAP %.4f · AUC %.4f · 에폭 %s" % (
    sys.argv[2], m["metrics"]["macro"]["f1@0.80"], m["metrics"]["map"],
    m["metrics"]["roc_auc_binary"], m["conditions"].get("epochs_ran")))
PY
    return 0
}

write_status
say "=== 2·3단계 선별 시작 (기준 모델 $(cat $STATE/hp_base.txt 2>/dev/null)) ==="

for name in $ORDER; do
    id=$(id_of "$name"); cfg=$(cfg_of "$name")
    if [ "$(date +%s)" -ge "$SCREEN_UNTIL" ]; then
        skipped_list="$skipped_list $name"; continue
    fi
    if [ ! -f "$cfg" ]; then
        say "$id — config 가 없다"; skipped_list="$skipped_list $name(config)"; continue
    fi
    current="선별 $name"; write_status
    say "$id — 시작"
    if run_one "$cfg" "$id"; then done_list="$done_list $name"; fi
    write_status
done

say "=== 선별 끝 ·$done_list ==="

# ── 4단계 — 선별 1위를 5조각으로 ─────────────────────────────────────────
current="4단계 후보 선정"; write_status
best=$(python3 - <<'PY'
import glob, json, os
rows = []
for p in glob.glob("/data/runs/fp_output/hp[23]-*-f0/seed42/eval_last/metrics.json"):
    rid = os.path.basename(p.split("/seed42")[0])
    name = rid.split("-", 1)[1].rsplit("-f0", 1)[0]
    m = json.load(open(p, encoding="utf-8"))
    rows.append((m["metrics"]["macro"]["f1@0.80"], name))
# 1단계 기준선(조각 0)도 같이 놓고 본다
base = "/data/runs/fp_output/hp1-f0/seed42/eval_last/metrics.json"
if os.path.exists(base):
    b = json.load(open(base, encoding="utf-8"))["metrics"]["macro"]["f1@0.80"]
    print("# 1단계 기준선(조각 0) macro F1@0.80 = %.4f" % b)
for f1, name in sorted(rows, reverse=True):
    print("# %-8s %.4f" % (name, f1))
print(sorted(rows, reverse=True)[0][1] if rows else "")
PY
)
echo "$best" | sed -n '/^#/p'
pick=$(echo "$best" | sed -n '$p')
[ -z "$pick" ] && { say "선별 결과가 없다 — 4단계 생략"; exit 1; }
say "4단계 후보: $pick"

ver=$(sed -E 's/^g9-v([0-9]+)([nsmlx])$/\1/' "$STATE/hp_base.txt")
sc=$(sed -E 's/^g9-v([0-9]+)([nsmlx])$/\2/' "$STATE/hp_base.txt")
python3 scripts/make_hp_configs.py --version "$ver" --scale "$sc" --promote "$pick" || exit 1

for f in 1 2 3 4 0; do   # 조각 0 은 선별에서 이미 돌았을 수 있으니 마지막에 둔다
    id="hp4-$pick-f$f"
    if [ "$(date +%s)" -ge "$HARD_UNTIL" ]; then
        say "$id — 학습 시작 마감을 넘겼다. 시작하지 않는다"; continue
    fi
    current="4단계 $id"; write_status
    say "$id — 시작"
    run_one "experiments/configs/$id.yaml" "$id"
    write_status
done

current="끝남"; write_status
say "=== 2차 끝 ==="
