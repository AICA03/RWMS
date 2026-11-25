#!/usr/bin/env bash
# (서버에서) 앞 차수 제거 실험 데이터셋 — 11/25 팀장 지시. 학습 2-11 · 3-11 · 4-11 · 5-11차(2~11차 = 811c 의 train · val · test 합침)
# · 검증 = 그룹핑된 12차 1,620장(abl12_val12). 바탕 레시피는 기준과 같다(자르기 끔은 큐 인자 · 과볼록 변형본 ×2).
#   make_abl12_roots.py 산출(abl12_*)을 올리고, 811 검증·시험 과볼록 변형본 26장(__a2)을 ocaug_v11_811/images 에 넣은 뒤
#   bash srv_build_abl12.sh
set -eu
cd /data/kdh/field_cls
PY=/data/venv/bin/python3
echo "== 2~11차 이미지 링크(abl12_all/train/images)"
mkdir -p abl12_all/train/images
$PY - << 'EOF'
import os
base = "/data/kdh/field_cls"
for ln in open("abl12_all/image_src.tsv", encoding="utf-8"):
    f, p = ln.rstrip("\n").split("\t")
    dst = os.path.join("abl12_all/train/images", f)
    if os.path.lexists(dst):
        os.remove(dst)
    os.symlink(os.path.join(base, p), dst)
EOF
echo "링크 $(ls abl12_all/train/images | wc -l) · 깨진 링크 $(find abl12_all/train/images -xtype l | wc -l)"
for r in 2 3 4 5; do
  mkdir -p abl12_r$r/train abl12_r$r/val/images
  ln -sfn ../../abl12_all/train/images abl12_r$r/train/images
done
echo "== 12차 검증 루트(abl12_val12 · 그룹핑된 12차)"
mkdir -p abl12_val12/train/images abl12_val12/val
ln -sfn ../../dataset_v12add/images abl12_val12/val/images
for r in 2 3 4 5; do
  rm -rf ds_v12abl_r$r ds_v12abl_r${r}ocaug2
  $PY build_cls_dataset.py --src abl12_r$r abl12_val12 --out ds_v12abl_r$r --splits train val
  $PY make_ocrep_v8c.py --src ds_v12abl_r$r --tag ocaug --aug-dir ocaug_v11_811/images --mults 2
done
echo "== 장수"
for r in 2 3 4 5; do d=ds_v12abl_r${r}ocaug2; echo "$d train $(find $d/train -type l | wc -l) · val $(find $d/val -type l | wc -l) · 깨진 링크 $(find -L $d -type l | wc -l) · multihot $(($(wc -l < $d/multihot.csv)-1))"; done
df -h / | tail -1
