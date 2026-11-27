#!/usr/bin/env bash
# ncloud weld-gpu(L4 ×4)용 큐 템플릿 — GIST queue_grid.sh 와 같은 구조에 GPU 4장 레인 분배만 더했다.
# 런 목록(모델 × 시드)을 4줄로 나눠 GPU 하나에 한 줄씩 동시에 돈다.
#
#   (서버에서) cd /data/kdh/field_cls
#   RES=1120 DATA=ds_v23456 PREFIX=v23456 SEEDS="42 1337 2026" SRCS=/data/kdh/field_cls/dataset_v23456 \
#     setsid nohup bash queue_ncloud_template.sh > queue_ncloud.log 2>&1 < /dev/null &
#
# 재시작 안전: 완료 런(metrics.json)은 skip 한다. 런 폴더를 지우지 않는다.
# 끝나면 DONE_ncloud 마커를 만든다 — 로컬은 이 마커를 보고 회수·정지한다.
set -u
cd /data/kdh/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4   # vCPU 32 / 4레인
PY=/data/venv/bin/python3                    # setsid·비대화형에선 venv 자동 활성화가 안 된다

RES=${RES:?해상도} DATA=${DATA:?빌드 폴더} PREFIX=${PREFIX:?런 접두사}
SRCS=${SRCS:?평가 매니페스트 루트}
SEEDS=${SEEDS:-"42"}
MODELS=${MODELS:-"yolo11n-cls.pt yolo11s-cls.pt yolo11m-cls.pt yolo11l-cls.pt"}
LANES=${LANES:-"0 1 2 3"}

# 런 목록 만들기: "모델 시드" 한 줄씩
JOBS=()
for m in $MODELS; do for seed in $SEEDS; do JOBS+=("$m $seed"); done; done
N_LANES=$(echo $LANES | wc -w)

run_lane() {  # $1 = GPU 번호, $2 = 레인 순번 — 런 목록에서 순번 % 레인수 == 내 순번인 것만 돈다
  local gpu=$1 idx=$2 i=0
  for job in "${JOBS[@]}"; do
    if [ $((i % N_LANES)) -eq "$idx" ]; then
      set -- $job; m=$1; seed=$2
      tag=${m%-cls.pt}; tag=${tag#yolo}
      out="runs_cls/${PREFIX}_${tag}_${RES}_s${seed}"
      if [ -f "$out/metrics.json" ]; then echo "skip $out"
      else
        echo "[$(date +%H:%M:%S)] gpu$gpu start $out"
        CUDA_VISIBLE_DEVICES=$gpu $PY train_field_cls.py --model "$m" --data "$DATA" --imgsz "$RES" \
            --epochs 30 --seed "$seed" --device 0 --workers 4 --out "$out" \
          && CUDA_VISIBLE_DEVICES=$gpu $PY eval_field_cls.py --weights "$out/weights/last.pt" \
               --src $SRCS --imgsz "$RES" --device 0 \
               --out "$out/metrics.json" --preds "$out/preds.csv" \
          && echo "[$(date +%H:%M:%S)] gpu$gpu done  $out" || echo "[$(date +%H:%M:%S)] gpu$gpu FAIL  $out"
      fi
    fi
    i=$((i + 1))
  done
}

idx=0
for gpu in $LANES; do
  run_lane "$gpu" "$idx" >> "lane_gpu$gpu.log" 2>&1 &   # >> — 재시작해도 이전 기록(FAIL 등)이 남게
  idx=$((idx + 1))
done
wait
cat lane_gpu*.log | grep -E "done|FAIL" | sort
touch DONE_ncloud
echo "== 큐 완료 $(date) =="
