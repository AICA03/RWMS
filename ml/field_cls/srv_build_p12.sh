#!/usr/bin/env bash
# (서버에서) 811 학습셋 + 12차 전부 데이터셋 만들기 — 11/25 팀장 지시 실험 ②. 12차는 전부 학습(검증은 811 그대로).
#   dataset_v12add/images + all/train_manifest.csv 가 올라와 있어야 한다(SHA256SUMS.txt 대조 뒤).
#   bash srv_build_p12.sh
set -eu
cd /data/kdh/field_cls
PY=/data/venv/bin/python3
echo "== SHA 대조(12차 크롭)"; (cd dataset_v12add && sha256sum -c SHA256SUMS.txt | grep -c ': OK$')
echo "== 12차 루트(dataset_v12add_all · train 만 · val 은 빈 매니페스트)"
mkdir -p dataset_v12add_all/train dataset_v12add_all/val/images
ln -sfn ../../dataset_v12add/images dataset_v12add_all/train/images
cp dataset_v12add/all/train_manifest.csv dataset_v12add/all/val_manifest.csv dataset_v12add_all/
echo "== ds_v11_811p12 = 811 학습(dataset_v7c · v8addc · v11add_811) + 12차 · 검증 = 811"
rm -rf ds_v11_811p12 ds_v11_811p12ocaug2
$PY build_cls_dataset.py --src dataset_v7c dataset_v8addc dataset_v11add_811 dataset_v12add_all --out ds_v11_811p12 --splits train val
echo "== 과볼록 변형본 ×2(기준 레시피와 같게)"
$PY make_ocrep_v8c.py --src ds_v11_811p12 --tag ocaug --aug-dir ocaug_v11_811/images --mults 2
echo "== 장수"; for d in ds_v11_811 ds_v11_811ocaug2 ds_v11_811p12 ds_v11_811p12ocaug2; do echo "$d train $(find $d/train -type l | wc -l) · val $(find $d/val -type l | wc -l) · multihot $(($(wc -l < $d/multihot.csv)-1))"; done
df -h / | tail -1
