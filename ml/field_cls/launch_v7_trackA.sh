#!/usr/bin/env bash
# 트랙 A 상주 런처 — GIST V100 이 외부 프로세스(네임스페이스 밖 PID)에 점유돼 있어(11/6 01시 28.4G·98%)
# ① ds_v7 빌드·검증 → ② GPU 점유 해소 대기 → ③ 1에폭 게이트(8.4.138·py3.8 호환 확인) → ④ 본 큐 발사.
#   (파드에서) cd /data/field_cls
#   setsid nohup bash launch_v7_trackA.sh > launch_v7A.log 2>&1 < /dev/null &
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=2 MKL_NUM_THREADS=2

# ⓪ dataset_v7 업로드 완료 대기 — SHA 전수 검증이 통과할 때까지(업로드와 병행 가동용, 5분 간격)
until [ -f dataset_v7/SHA256SUMS.txt ] \
      && (cd dataset_v7 && tr -d "\r" < SHA256SUMS.txt | sha256sum -c --quiet > /dev/null 2>&1); do
  echo "[$(date +%F' '%H:%M:%S)] dataset_v7 업로드 대기"
  sleep 300
done
echo "dataset_v7 SHA 전수 확인 $(date)"

# ① 빌드 (멱등) — field_labels 5클래스 매핑이라 폴더는 정확히 5개 생긴다
if [ ! -d ds_v7/train ]; then
  python3 build_cls_dataset.py --src /data/field_cls/dataset_v7 --out /data/field_cls/ds_v7 \
    || { touch FAIL_v7A_build; exit 1; }
fi
n_train=$(find ds_v7/train -type l | wc -l)
n_val=$(find ds_v7/val -type l | wc -l)
n_cls=$(ls ds_v7/train | wc -l)
echo "ds_v7: train $n_train val $n_val 클래스 $n_cls"
{ [ "$n_train" -eq 6083 ] && [ "$n_val" -eq 825 ] && [ "$n_cls" -eq 5 ]; } \
  || { echo "빌드 검증 불일치"; touch FAIL_v7A_build; exit 1; }

# ② GPU 대기 — 26s rectS 1120 배치 16 ≈ 13G 필요 → used ≤ 17000MiB(여유 ≥ 15G) 2회 연속(5분 간격)
ok=0
while [ "$ok" -lt 2 ]; do
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
  if [ "$used" -le 17000 ]; then ok=$((ok+1)); else ok=0; fi
  echo "[$(date +%F' '%H:%M:%S)] GPU used ${used}MiB ok=$ok"
  [ "$ok" -lt 2 ] && sleep 300
done

# ③ 1에폭 게이트 — 서버 ultralytics 8.4.138·py3.8 에서 새 트레이너 경로 전 체인 확인
g=runs_cls/_gate_v7A
rm -rf "$g"
python3 train_field_cls.py --model yolo26s-cls.pt --data ds_v7 --imgsz 1120 --rect 1493 1120 \
    --epochs 1 --seed 42 --device 0 --workers 2 --out "$g" \
  && python3 eval_field_cls.py --weights "$g/weights/last.pt" --src /data/field_cls/dataset_v7 \
       --imgsz 1120 --rect 1493 1120 --batch 8 --device 0 \
       --out "$g/metrics.json" --preds "$g/preds.csv" \
  || { touch FAIL_v7A_gate; exit 1; }
rm -rf "$g"
echo "GATE_OK $(date)"

# ④ 본 큐 12런
bash queue_v7_trackA.sh
