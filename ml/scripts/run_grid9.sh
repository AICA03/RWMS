#!/usr/bin/env bash
# 1차 실험 — 9클래스 버전 x 스케일 전수조사 (3버전 x 5스케일 x 5조각 = 75회)
#
# 이 스크립트가 지키는 것 (사고 1·2에서 얻은 것들)
#   - 끝난 조각은 건너뛴다. 죽어도 다시 실행하면 남은 것부터 돈다
#   - 진행 확인은 프로세스 이름이 아니라 결과 파일로 한다 (`pgrep -f` 는 자기 명령줄을 잡는다)
#   - 학습이 끝났는데 평가만 없는 경우는 평가만 다시 돈다 (재학습하지 않는다)
#   - `evaluate_cls.py` 에 --seed 를 반드시 넘긴다 (빠뜨리면 조용히 첫 시드만 평가한다)
#   - 실패해도 멈추지 않는다. 기록하고 다음으로 넘어간다
#
# 실행:
#   setsid nohup bash scripts/run_grid9.sh >> /data/runs/stage3/grid9.log 2>&1 </dev/null &
# 확인:
#   cat /data/runs/stage3/grid9_status.txt

set -u

cd /data/fp_output || exit 1
export WELD_DATA_ROOT=/data/intel_weld_full/raid/intel_robotic_welding_dataset

RUNS=/data/runs/fp_output
STATE=/data/runs/stage3
STATUS=$STATE/grid9_status.txt
mkdir -p "$STATE"

VERSIONS="11 26 8"     # v11 먼저 — 시간이 모자라면 한 계열이라도 온전히 남는다
SCALES="n s m l x"
FOLDS="0 1 2 3 4"
GPU_WAIT_MAX=12        # 5분 x 12 = 최대 1시간까지 기다린다
# 이 장치는 우리 전용이 아니다(09-18 조사). 띄우기 전에 여유를 잰다.
# 기준은 실측이다 — yolo26x · batch 128 · 480x224 가 최대 20,146MiB 를 썼다.
gpu_need() {
    case "$1" in
        l | x) echo 22000 ;;
        *) echo 12000 ;;
    esac
}

started=$(date '+%Y-%m-%d %H:%M:%S')
current="준비 중"
ok=0
fail=0
skip=0
failed_ids=""

stamp() { date '+%m-%d %H:%M:%S'; }

write_status() {
    n_metrics=$(ls -1 $RUNS/g9-*/seed42/metrics.json 2>/dev/null | wc -l)
    {
        echo "9클래스 버전 x 스케일 전수조사 (75회)"
        echo "시작 $started · 갱신 $(date '+%Y-%m-%d %H:%M:%S')"
        echo
        echo "이번 실행: 신규 완료 $ok · 건너뜀 $skip · 실패 $fail"
        echo "결과 파일(metrics.json) 총 $n_metrics / 75"
        echo "현재: $current"
        [ -n "$failed_ids" ] && echo "실패한 것:$failed_ids"
    } > "$STATUS"
}

wait_for_env() {
    # 파드가 재생성되면 패키지가 없다. 자동 복구가 끝날 때까지 기다린다
    for _ in $(seq 1 60); do
        if python3 -c 'import yaml, torch, ultralytics, sklearn' 2>/dev/null; then return 0; fi
        current="패키지 복구 대기"; write_status
        echo "$(stamp) 패키지가 아직 없다 — 60초 뒤 다시 본다"
        sleep 60
    done
    echo "$(stamp) 패키지 복구를 1시간 기다렸으나 안 된다 — 중단"
    return 1
}

wait_for_gpu() {
    need=$(gpu_need "$1")
    for i in $(seq 1 $GPU_WAIT_MAX); do
        used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1)
        total=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -1)
        [ -z "${used:-}" ] && return 0          # 못 재면 그냥 진행한다
        free=$((total - used))
        [ "$free" -ge "$need" ] && return 0
        current="GPU 여유 대기 (${free}MiB < ${need}MiB) $i/$GPU_WAIT_MAX"; write_status
        echo "$(stamp) GPU 여유 ${free}MiB — 5분 뒤 다시 본다 ($i/$GPU_WAIT_MAX)"
        sleep 300
    done
    echo "$(stamp) GPU 여유를 1시간 기다렸다 — 그냥 띄운다 (실패하면 기록하고 넘어간다)"
    return 0
}

wait_for_env || exit 1

echo "$(stamp) === 9클래스 전수조사 시작 ==="
write_status

for ver in $VERSIONS; do
for sc in $SCALES; do
for f in $FOLDS; do
    id="g9-v${ver}${sc}-f${f}"
    cfg="experiments/configs/${id}.yaml"
    out="$RUNS/$id/seed42"

    if [ ! -f "$cfg" ]; then
        echo "$(stamp) $id — config 가 없다. 건너뛴다"; fail=$((fail + 1)); failed_ids="$failed_ids $id(config)"; write_status; continue
    fi
    if [ -f "$out/metrics.json" ]; then
        skip=$((skip + 1)); write_status; continue
    fi

    current="$id"; write_status
    wait_for_gpu "$sc"

    # 분할 폴더는 이미 있으면 그대로 쓴다 (prepare_cls 가 표시 파일로 판단한다)
    if ! python3 src/prepare_cls.py --config "$cfg" >> "$STATE/grid9_prepare.log" 2>&1; then
        echo "$(stamp) $id — FAIL(prepare)"; fail=$((fail + 1)); failed_ids="$failed_ids $id(prepare)"; write_status; continue
    fi

    if [ ! -f "$out/weights/best.pt" ]; then
        echo "$(stamp) $id — 학습 시작"
        t0=$(date +%s)
        if ! python3 src/train_cls.py --config "$cfg" >> "$STATE/grid9_train.log" 2>&1; then
            echo "$(stamp) $id — FAIL(train)"; fail=$((fail + 1)); failed_ids="$failed_ids $id(train)"; write_status; continue
        fi
        echo "$(stamp) $id — 학습 끝 ($(( ($(date +%s) - t0) / 60 ))분)"
    else
        echo "$(stamp) $id — 가중치가 있다. 평가만 한다"
    fi

    if ! python3 src/evaluate_cls.py --config "$cfg" --seed 42 >> "$STATE/grid9_eval.log" 2>&1; then
        echo "$(stamp) $id — FAIL(eval)"; fail=$((fail + 1)); failed_ids="$failed_ids $id(eval)"; write_status; continue
    fi

    ok=$((ok + 1))
    echo "$(stamp) $id — OK ($(python3 -c "
import json
m = json.load(open('$out/metrics.json'))['metrics']
print('macro F1@0.80 %.4f · mAP %.4f · AUC %.4f' % (m['macro']['f1@0.80'], m['map'], m['roc_auc_binary']))
" 2>/dev/null))"
    write_status
done
done
done

current="끝남"
write_status
echo "$(stamp) === 끝 — 신규 $ok · 건너뜀 $skip · 실패 $fail ==="
