#!/usr/bin/env bash
# GPU 서버에서 실험 하나를 끝까지 돌린다: 학습 폴더 준비 → 학습 → val 평가.
# 사용 (코드 폴더에서): bash scripts/run_pipeline.sh experiments/configs/exp-0001.yaml
# SSH가 끊겨도 돌게 하려면: setsid nohup bash scripts/run_pipeline.sh <config> > <로그 파일> 2>&1 < /dev/null &
set -euo pipefail
config="$1"
cd "$(dirname "$0")/.."
export WELD_DATA_ROOT="${WELD_DATA_ROOT:-/data/intel_weld_full/raid/intel_robotic_welding_dataset}"
export YOLO_CONFIG_DIR="${YOLO_CONFIG_DIR:-/data/.config/Ultralytics}"
stamp() { date '+%F %T'; }
echo "[$(stamp)] prepare  $config"; python3 -u src/prepare_cls.py --config "$config"
echo "[$(stamp)] train    $config"; python3 -u src/train_cls.py --config "$config"
echo "[$(stamp)] evaluate $config"; python3 -u src/evaluate_cls.py --config "$config"
echo "[$(stamp)] done"
