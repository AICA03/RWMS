# -*- coding: utf-8 -*-
"""ds_v8 → 5-fold 학습용 ds_v8f{0..4} 생성 (서버 /data/kdh/field_cls 에서 실행).

ds_v8f{k}/train = ds_v8/train 에서 folds_v8_k5.csv 의 fold==k 파일 제외(심링크 재링크),
val = ds_v8/val 동일, multihot.csv = ds_v8 사본(여분 행 무해 — bal 빌더 선례).
"""
from __future__ import annotations

import csv
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8")
BASE = "/data/kdh/field_cls"
SRC = os.path.join(BASE, "ds_v8")
K = 5

fold_of = {}
with open(os.path.join(BASE, "folds_v8_k5.csv"), encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        fold_of[r["file"]] = int(r["fold"])

classes = sorted(os.listdir(os.path.join(SRC, "train")))
all_files = {c: sorted(os.listdir(os.path.join(SRC, "train", c))) for c in classes}
n_total = sum(len(v) for v in all_files.values())
assert n_total == len(fold_of), (n_total, len(fold_of))
missing = [f for v in all_files.values() for f in v if f not in fold_of]
assert not missing, missing[:5]

for k in range(K):
    out = os.path.join(BASE, f"ds_v8f{k}")
    if os.path.exists(out):
        shutil.rmtree(out)
    n_tr = n_held = 0
    for c in classes:
        dst = os.path.join(out, "train", c)
        os.makedirs(dst)
        for f in all_files[c]:
            if fold_of[f] == k:
                n_held += 1
                continue
            os.symlink(os.path.realpath(os.path.join(SRC, "train", c, f)), os.path.join(dst, f))
            n_tr += 1
        vdst = os.path.join(out, "val", c)
        os.makedirs(vdst)
        for f in sorted(os.listdir(os.path.join(SRC, "val", c))):
            os.symlink(os.path.realpath(os.path.join(SRC, "val", c, f)), os.path.join(vdst, f))
    shutil.copy2(os.path.join(SRC, "multihot.csv"), os.path.join(out, "multihot.csv"))
    print(f"ds_v8f{k}: train {n_tr} (제외 {n_held})")
print("5-fold ds 빌드 완료")
