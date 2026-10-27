#!/usr/bin/env bash
# 현장 분류 1차 큐 — ① v2 기준선(11n·224·시드5) ② v2+v3 동일 조건(11n·224·시드5, 인접 비교용)
#                    ③ v2+v3 해상도 스캔(320/480/640·시드3)
# 인접 세대 비교가 해상도 스캔보다 먼저다 (10/27 팀장 지시). 224 결과는 스캔의 224 지점으로 재사용.
#
#   (setsid nohup bash /data/field_cls/queue_field_cls.sh > /data/field_cls/queue1.log 2>&1 < /dev/null &)
#
# 재시작 안전: 완료 런(metrics.json 존재)은 건너뛰고, 시작 시 미완 런 폴더는 지운다.
# GIST 파드는 과금이 없어 자동 종료는 넣지 않는다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2   # 파드 CPU 쿼터 4코어 — 과점유 방지 (ncloud 8차 교훈)

SEEDS5="42 1337 2026 7 123"
SEEDS3="42 1337 2026"

# 중단된 런 잔해 정리 (metrics.json 없으면 미완)
mkdir -p runs_cls
for d in runs_cls/*/; do
  [ -d "$d" ] || continue
  [ -f "${d}metrics.json" ] || { echo "partial 제거 $d"; rm -rf "$d"; }
done

run_one() {  # run_one <data_dir> <src_roots...> -- <name> <imgsz> <seed>
  local data=$1; shift
  local srcs=()
  while [ "$1" != "--" ]; do srcs+=("$1"); shift; done
  shift
  local name=$1 imgsz=$2 seed=$3
  local out="runs_cls/${name}_s${seed}"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; return 0; fi
  echo "[$(date +%H:%M:%S)] start $out"
  python3 train_field_cls.py --model yolo11n-cls.pt --data "$data" --imgsz "$imgsz" \
    --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
    && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src "${srcs[@]}" \
         --imgsz "$imgsz" --device 0 --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
}

# ── 1) v2 기준선: 11n · 224 · 시드 5 ──────────────────────────────
if [ ! -d ds_v2 ]; then
  python3 build_cls_dataset.py --src /data/field_cls/dataset_v2 --out ds_v2 || exit 1
fi
for seed in $SEEDS5; do
  run_one ds_v2 /data/field_cls/dataset_v2 -- v2_11n_224 224 "$seed"
done
touch DONE_v2_baseline
echo "== v2 기준선 완료 $(date) =="

# ── v3 도착 대기 (업로드 병행 중) — train 1,063장 확인될 때까지 최대 2시간 ──
waited=0
while :; do
  n=$(find /data/field_cls/dataset_v3/train -type f 2>/dev/null | wc -l)
  [ "$n" -eq 1063 ] && [ -f /data/field_cls/dataset_v3/train_manifest.csv ] && break
  if [ "$waited" -ge 7200 ]; then echo "dataset_v3 2시간 내 미도착(현재 ${n}장) — 중단"; exit 1; fi
  echo "dataset_v3 대기 중 (${n}/1063)"; sleep 60; waited=$((waited + 60))
done

if [ ! -d ds_v23 ]; then
  python3 build_cls_dataset.py --src /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 \
    --out ds_v23 || exit 1
fi

# ── 2) v2+v3 동일 조건 (인접 비교): 11n · 224 · 시드 5 ────────────
for seed in $SEEDS5; do
  run_one ds_v23 /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 -- v23_11n_224 224 "$seed"
done
touch DONE_v23_baseline
echo "== v2+v3 동일 조건 완료 $(date) =="

# ── 3) v2+v3 해상도 스캔: 320/480/640 · 시드 3 (224는 ②에서 확보) ──
for res in 320 480 640; do
  for seed in $SEEDS3; do
    run_one ds_v23 /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 -- "v23_11n_${res}" "$res" "$seed"
  done
done
touch DONE_v23_res
echo "== v2+v3 해상도 스캔 완료 $(date) =="
