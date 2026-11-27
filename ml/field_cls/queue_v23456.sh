#!/usr/bin/env bash
# v23456 — ① 기준선 11n·800·str × 시드 3(--save_period 5, 에폭 곡선 동시 추출 — 10/30 에폭 정책)
#          ② 버전×스케일 격자 15모델 × 시드 42 (11n 은 기준선 심링크 재사용 → 신규 14런)
#   10/30 팀장 결정: 6차 편입(v23456) 후 모델×스케일 교차검증. 해상도·가로세로비는 v234/v2345 결과로 끝(재실험 없음).
#   데이터 = 통합 정본 manifests_v23456(train 4,997 · val 630, v2·v3 평가분 560장은 train 으로 이동) — 오버랩 정정 라벨.
#   선행: dataset_v6 업로드 · dataset_v2/test · dataset_v3/test 업로드 · manifests_v23456 업로드 (이 스크립트가 조립·왜곡 사본·분류 폴더까지 만든다)
#   (setsid nohup bash /data/field_cls/queue_v23456.sh > /data/field_cls/queue_v23456.log 2>&1 < /dev/null &)
# 격자 해상도는 기본 800 — 격자 시작 전에 파일 GRID_RES 에 다른 값을 적으면 그 해상도로 돈다(예: echo 1120 > GRID_RES).
# 재시작 안전: 조립·사본·분류 폴더는 있으면 건너뜀, 완료 런(metrics.json)은 skip. 런 폴더를 지우지 않는다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

MAN=/data/field_cls/manifests_v23456
ORIG=/data/field_cls/dataset_v23456
STR=/data/field_cls/dataset_v23456str
DS=ds_v23456str
ROOTS="/data/field_cls/dataset_v2 /data/field_cls/dataset_v3 /data/field_cls/dataset_v4 /data/field_cls/dataset_v5 /data/field_cls/dataset_v6"

# ── 0) 조립(심링크) → 왜곡 사본(dataset_v2345str 의 기존 사본은 하드링크로 재사용) → 분류 폴더 ──
if [ ! -f "$ORIG/val_manifest.csv" ]; then
  python3 assemble_manifest_root.py --manifests "$MAN" --out "$ORIG" --roots $ROOTS --splits train val || exit 1
fi
if [ ! -f "$STR/val_manifest.csv" ]; then
  for sp in train val; do
    mkdir -p "$STR/$sp/images"
    tail -n +2 "$ORIG/${sp}_manifest.csv" | cut -d, -f1 | tr -d '\r' | while read -r f; do
      [ -e "$STR/$sp/images/$f" ] && continue
      for old in dataset_v2345str/train/images dataset_v2345str/val/images; do
        [ -f "$old/$f" ] && { ln "$old/$f" "$STR/$sp/images/$f"; break; }
      done
    done
    echo "[$(date +%H:%M:%S)] $sp: 기존 왜곡 사본 재사용 $(ls "$STR/$sp/images" | wc -l)장"
  done
  python3 make_stretch_copies.py --src "$ORIG" --out "$STR" || exit 1
fi
if [ ! -d "$DS" ]; then
  python3 build_cls_dataset.py --src "$STR" --out "$DS" || exit 1
fi
for c in good porosity crack overlap burnthrough overconvex missing offweld; do
  echo -n "$c train=$(ls $DS/train/$c 2>/dev/null | wc -l) val=$(ls $DS/val/$c 2>/dev/null | wc -l) · "
done; echo

# ── 1) 기준선 800·str × 시드 3 + 체크포인트 곡선 ──
for seed in 42 1337 2026; do
  out="runs_cls/v23456_11n_800str_s${seed}"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
  echo "[$(date +%H:%M:%S)] start $out"
  python3 train_field_cls.py --model yolo11n-cls.pt --data "$DS" --imgsz 800 \
    --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" --save_period 5 \
    || { echo "[$(date +%H:%M:%S)] FAIL  $out (train)"; continue; }
  # ultralytics 는 epochN.pt 를 0부터 센 번호로 저장한다(완료 에폭 = N+1)
  for w in "$out"/weights/epoch*.pt; do
    [ -f "$w" ] || continue
    n=$(basename "$w" .pt); n=${n#epoch}
    [ -f "$out/metrics_ep${n}.json" ] && continue
    python3 eval_field_cls.py --weights "$w" --src "$STR" --imgsz 800 --device 0 \
      --out "$out/metrics_ep${n}.json" --preds "$out/preds_ep${n}.csv" \
      || echo "[$(date +%H:%M:%S)] FAIL  $out eval ep$n"
  done
  python3 eval_field_cls.py --weights "$out/weights/last.pt" --src "$STR" --imgsz 800 --device 0 \
    --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out (eval)"
done
touch DONE_v23456_baseline
echo "== v23456 기준선 완료 $(date) =="

# ── 2) 버전×스케일 격자 15모델 × s42 ──
GRID_RES=$(cat GRID_RES 2>/dev/null || echo 800)
echo "[$(date +%H:%M:%S)] 격자 해상도: $GRID_RES"
rm -f HOLD_GRID   # 10/27 장치 — 남아 있으면 queue_grid.sh 가 해상도 스캔으로 샌다
if [ "$GRID_RES" = "800" ] && [ ! -e runs_cls/v23456str_11n_800_s42 ] && [ -f runs_cls/v23456_11n_800str_s42/metrics.json ]; then
  ln -s v23456_11n_800str_s42 runs_cls/v23456str_11n_800_s42 && echo "11n 심링크 생성(기준선 재사용)"
fi
RES=$GRID_RES DATA=$DS PREFIX=v23456str SEEDS=42 SRCS=$STR bash queue_grid.sh
touch DONE_v23456_grid1
echo "== v23456 버전×스케일 1단 완료 $(date) =="
