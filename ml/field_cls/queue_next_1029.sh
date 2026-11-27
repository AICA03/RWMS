#!/usr/bin/env bash
# ⑧.5 10/29 체인 — 교호작용 스팟(str × 640, 시드 3) → 버전×스케일 격자 1단(15모델·시드 42 · 800·str)
#    입력 표현 확정: str(왜곡 리사이즈) — 보고서 ⑧. 격자 11n×s42 는 4-arm str 런을 심링크로 재사용.
#
#   (setsid nohup bash /data/field_cls/queue_next_1029.sh > /data/field_cls/queue_1029.log 2>&1 < /dev/null &)
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
SRC_STR=/data/field_cls/dataset_v234str

for d in runs_cls/v234_11n_640str_s*/ runs_cls/v234str_*/; do
  [ -d "$d" ] || continue
  [ -L "${d%/}" ] && continue   # 심링크(재사용 런)는 건드리지 않는다
  [ -f "${d}metrics.json" ] || { echo "partial 제거 $d"; rm -rf "$d"; }
done
[ -e runs_cls/v234str_11n_800_s42 ] || ln -s v234_11n_800str_s42 runs_cls/v234str_11n_800_s42

# ── 1) 교호작용 스팟: str × 640 (800 승자 재확인 — 입력 표현이 바뀌어도 해상도 서열 유지?) ──
for seed in 42 1337 2026; do
  out="runs_cls/v234_11n_640str_s${seed}"
  if [ -f "$out/metrics.json" ]; then echo "skip $out"; continue; fi
  echo "[$(date +%H:%M:%S)] start $out"
  python3 train_field_cls.py --model yolo11n-cls.pt --data ds_v234str --imgsz 640 \
    --epochs 30 --seed "$seed" --device 0 --workers 2 --out "$out" \
    && python3 eval_field_cls.py --weights "$out/weights/last.pt" --src $SRC_STR \
         --imgsz 640 --device 0 --out "$out/metrics.json" --preds "$out/preds.csv" \
    && echo "[$(date +%H:%M:%S)] done  $out" || echo "[$(date +%H:%M:%S)] FAIL  $out"
done
touch DONE_str640_spot
echo "== str×640 스팟 완료 $(date) =="

# ── 2) 격자 1단: 15모델 × 시드 42 · 800 · str — ⚠️ 팀장 게이트 대기 ──
# v5 도착(10/28 밤)으로 "격자를 v234 에서 돌릴지 v2345 로 갈아탈지"가 미결이다.
# 게이트 통과 시: touch /data/field_cls/GO_GRID_v234str 후 이 스크립트 재실행(스팟은 skip 됨).
if [ -f /data/field_cls/GO_GRID_v234str ]; then
  rm -f HOLD_GRID
  RES=800 DATA=ds_v234str PREFIX=v234str SEEDS=42 SRCS="$SRC_STR" bash queue_grid.sh
  echo "== 1029 체인(스팟+격자 1단) 완료 $(date) =="
else
  echo "격자 1단 보류 — GO_GRID_v234str 없음 (v234 vs v2345 팀장 게이트 대기) $(date)"
fi
