#!/usr/bin/env bash
# (서버에서) 앞 차수 제거 추가 조건(6-11 · 7-11차) + 학습 곡선(2~11차 부품 단위 무작위 50% · 75%) 데이터셋 — 11/25 18:5x 팀장 지시.
#   srv_build_abl12.sh 를 돌린 뒤(abl12_all/train/images 링크 · abl12_val12 가 있어야 함) 새 루트 abl12_{r6,r7,sub50,sub75} 를 올리고
#   bash srv_build_abl12_more.sh r6 r7 sub50 sub75
set -eu
cd /data/kdh/field_cls
PY=/data/venv/bin/python3
[ -d abl12_all/train/images ] && [ -f abl12_val12/val_manifest.csv ] || { echo "srv_build_abl12.sh 먼저"; exit 1; }
for r in "$@"; do
  mkdir -p abl12_$r/train abl12_$r/val/images
  ln -sfn ../../abl12_all/train/images abl12_$r/train/images
  rm -rf ds_v12abl_$r ds_v12abl_${r}ocaug2
  $PY build_cls_dataset.py --src abl12_$r abl12_val12 --out ds_v12abl_$r --splits train val
  $PY make_ocrep_v8c.py --src ds_v12abl_$r --tag ocaug --aug-dir ocaug_v11_811/images --mults 2
done
echo "== 장수"
for r in "$@"; do d=ds_v12abl_${r}ocaug2; echo "$d train $(find $d/train -type l | wc -l) · val $(find $d/val -type l | wc -l) · 깨진 링크 $(find -L $d -type l | wc -l) · multihot $(($(wc -l < $d/multihot.csv)-1))"; done
df -h / | tail -1
