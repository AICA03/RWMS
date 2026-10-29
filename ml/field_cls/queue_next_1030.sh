#!/usr/bin/env bash
# 4단계 버전×스케일 15모델 × 시드 42 — v2345 · 800 · str (10/29 팀장 확정 4단계, "밀릴 수 있음")
#   해상도×가로세로비(마커 DONE_v2345_resasp) 뒤에 이어 돈다. queue_grid.sh 를 재사용한다.
#   (setsid nohup bash /data/field_cls/queue_next_1030.sh > /data/field_cls/queue_1030.log 2>&1 < /dev/null &)
# 선행 처리 ① HOLD_GRID 마커가 있으면 queue_grid.sh 가 해상도 스캔으로 새므로 지운다(10/27 장치)
#          ② 11n 은 기준선 런(v2345_11n_800str_s42)과 같은 조건이라 격자 이름으로 심링크해 skip 시킨다
# 재시작 안전: queue_grid.sh 가 완료 런(metrics.json)을 skip 한다. 런 폴더를 지우지 않는다.
set -u
cd /data/field_cls
export PYTHONIOENCODING=utf-8

until [ -f DONE_v2345_resasp ]; do sleep 60; done
echo "[$(date +%H:%M:%S)] 해상도×가로세로비 완료 확인 — 버전×스케일 시작"

rm -f HOLD_GRID
if [ ! -e runs_cls/v2345str_11n_800_s42 ] && [ -f runs_cls/v2345_11n_800str_s42/metrics.json ]; then
  ln -s v2345_11n_800str_s42 runs_cls/v2345str_11n_800_s42 && echo "11n 심링크 생성(기준선 재사용)"
fi

RES=800 DATA=ds_v2345str PREFIX=v2345str SEEDS=42 SRCS=/data/field_cls/dataset_v2345str bash queue_grid.sh
touch DONE_v2345_grid1
echo "== 버전×스케일 1단 완료 $(date) =="
