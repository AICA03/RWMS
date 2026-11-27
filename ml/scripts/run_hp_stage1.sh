#!/usr/bin/env bash
# 2차(하이퍼파라미터) 앞부분 — 1차가 끝나면 사람 손 없이 이어진다.
#
#   0.5단계  75런 last.pt 평가 (학습 0회 · 약 50분)
#            1차 순위가 체크포인트 선택 버그에 오염돼 있다. fitness=(top1+top5)/2 인데
#            11클래스에서 top5 가 0.97~1.00 로 포화라, 65런 중 21런이 top1 최고와 다른
#            에폭을 골랐고 4런은 에폭 1~3을 골랐다. last.pt 는 그 선택을 없앤 값이다.
#            여기서 나온 순위로 2차 기준 모델을 정한다.
#   점검     hparams 통과로가 실제로 ultralytics 에 닿는지 1에폭으로 확인
#   1단계    patience 0 · 30에폭 완주 · best/last 둘 다 평가 · 5조각
#
# 실행:
#   setsid nohup bash scripts/run_hp_stage1.sh >> /data/runs/stage3/hp.log 2>&1 </dev/null &
# 확인:
#   cat /data/runs/stage3/hp_status.txt

set -u

cd /data/fp_output || exit 1
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
STATE=/data/runs/stage3
STATUS=$STATE/hp_status.txt
mkdir -p "$STATE"

current="시작"
stamp() { date '+%m-%d %H:%M:%S'; }
say() { echo "$(stamp) $*"; }
write_status() {
    {
        echo "2차 하이퍼파라미터 — 0.5단계/점검/1단계"
        echo "갱신 $(date '+%Y-%m-%d %H:%M:%S')"
        echo "현재: $current"
        echo "1차 best  결과: $(ls -1 $RUNS/g9-*/seed42/metrics.json 2>/dev/null | wc -l) / 75"
        echo "1차 last  결과: $(ls -1 $RUNS/g9-*/seed42/eval_last/metrics.json 2>/dev/null | wc -l) / 75"
        echo "1단계     결과: $(ls -1 $RUNS/hp1-f*/seed42/eval_last/metrics.json 2>/dev/null | wc -l) / 5"
        [ -f "$STATE/hp_base.txt" ] && echo "2차 기준 모델: $(cat $STATE/hp_base.txt)"
    } > "$STATUS"
}

# ── 1차가 끝날 때까지 기다린다 ────────────────────────────────────────────
# 프로세스 이름으로 보지 않는다(사고 ②). 결과 파일 개수와 실제 학습 프로세스로 본다.
current="1차 완료 대기"; write_status
for _ in $(seq 1 480); do   # 최대 40시간
    n=$(ls -1 $RUNS/g9-*/seed42/metrics.json 2>/dev/null | wc -l)
    busy=$(ps -eo args | awk '/train_cls\.py/ && !/awk/' | wc -l)
    [ "$n" -ge 75 ] && [ "$busy" -eq 0 ] && break
    current="1차 완료 대기 ($n/75, 학습 프로세스 $busy)"; write_status
    sleep 300
done
say "1차 결과 $(ls -1 $RUNS/g9-*/seed42/metrics.json 2>/dev/null | wc -l)/75 · 2차 시작"

# ── 0.5단계 — 75런 last.pt 평가 (학습 0회) ───────────────────────────────
current="0.5단계 last.pt 평가"; write_status
for cfg in experiments/configs/g9-v*.yaml; do
    id=$(basename "$cfg" .yaml)
    [ -f "$RUNS/$id/seed42/eval_last/metrics.json" ] && continue
    [ -f "$RUNS/$id/seed42/weights/last.pt" ] || { say "$id — last.pt 가 없다. 건너뛴다"; continue; }
    if python3 src/evaluate_cls.py --config "$cfg" --seed 42 --checkpoint last >> "$STATE/hp_eval.log" 2>&1; then
        say "$id — last 평가 OK"
    else
        say "$id — FAIL(last 평가)"
    fi
    write_status
done

say "=== 순위 (best) ==="; python3 scripts/grid9_summary.py --checkpoint best
say "=== 순위 (last) ==="; python3 scripts/grid9_summary.py --checkpoint last

# 2차 기준 모델 — 사용자가 승인한 규칙(2026-09-25)대로 best 기준 macro F1@0.80 최고값.
# last 순위는 강건성 점검으로만 쓴다. last 도 깨끗한 기준이 아니다 — 선택은 없앴지만
# 조기 종료로 조건마다 에폭 수가 11~30 으로 다르다. 두 순위가 크게 엇갈리면 사람이 본다.
base=$(python3 scripts/grid9_summary.py --checkpoint best --winner)
[ -z "$base" ] && { say "기준 모델을 못 정했다 — 중단"; exit 1; }
echo "$base" > "$STATE/hp_base.txt"
say "2차 기준 모델: $base"
write_status

ver=$(echo "$base" | sed -E 's/^g9-v([0-9]+)([nsmlx])$/\1/')
sc=$(echo "$base" | sed -E 's/^g9-v([0-9]+)([nsmlx])$/\2/')
say "version=$ver scale=$sc"

# ── config 생성 ──────────────────────────────────────────────────────────
current="config 생성"; write_status
python3 scripts/make_hp_configs.py --version "$ver" --scale "$sc" || { say "config 생성 실패 — 중단"; exit 1; }

# ── 점검 — hparams 가 정말 ultralytics 에 닿는지 1에폭으로 확인 ──────────
current="hparams 통과로 점검"; write_status
if [ ! -f "$RUNS/probe-hp/seed42/weights/last.pt" ]; then
    python3 src/train_cls.py --config experiments/configs/probe-hp.yaml >> "$STATE/hp_train.log" 2>&1 \
        || { say "점검 학습 실패 — 중단"; exit 1; }
fi
python3 - <<'PY' || exit 1
import sys, yaml
a = yaml.safe_load(open("/data/runs/fp_output/probe-hp/seed42/args.yaml", encoding="utf-8"))
want = {"optimizer": "AdamW", "lr0": 0.000667, "cos_lr": True, "momentum": 0.9}


def same(got, expect):
    if isinstance(expect, float):
        return isinstance(got, (int, float)) and abs(float(got) - expect) < 1e-9
    return got == expect


bad = {k: (a.get(k), v) for k, v in want.items() if not same(a.get(k), v)}
print("점검 — args.yaml 에 실제로 들어간 값:", {k: a.get(k) for k in want})
if bad:
    print("hparams 가 닿지 않았다:", bad); sys.exit(1)
print("hparams 통과로 OK")
PY
grep -a "optimizer:" "$STATE/hp_train.log" | sed 's/\x1b\[[0-9;]*m//g' | tail -1

# ── 1단계 — patience 0 · 30에폭 완주 · 5조각 ─────────────────────────────
for f in 0 1 2 3 4; do
    id="hp1-f$f"
    cfg="experiments/configs/$id.yaml"
    out="$RUNS/$id/seed42"
    [ -f "$out/eval_last/metrics.json" ] && continue
    current="1단계 $id"; write_status
    if [ ! -f "$out/weights/last.pt" ]; then
        say "$id — 학습 시작"
        t0=$(date +%s)
        python3 src/train_cls.py --config "$cfg" >> "$STATE/hp_train.log" 2>&1 \
            || { say "$id — FAIL(train)"; continue; }
        say "$id — 학습 끝 ($(( ($(date +%s) - t0) / 60 ))분)"
    fi
    # best 와 last 를 둘 다 잰다 — 선택 버그의 비용을 5조각에서 직접 측정한다
    python3 src/evaluate_cls.py --config "$cfg" --seed 42 >> "$STATE/hp_eval.log" 2>&1 || say "$id — FAIL(eval best)"
    python3 src/evaluate_cls.py --config "$cfg" --seed 42 --checkpoint last >> "$STATE/hp_eval.log" 2>&1 || say "$id — FAIL(eval last)"
    say "$id — OK"
    write_status
done

current="1단계 끝"; write_status
say "=== 1단계 끝 ==="
