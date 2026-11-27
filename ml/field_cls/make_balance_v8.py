# -*- coding: utf-8 -*-
"""ds_v8 정상:결함 비율 변형 — 정상만 서브샘플, 중첩 사슬 (11/8 팀장 지시, A/B 비율 실험).

정상 비율 {70, 60, 50, 40}% — 결함 1,556 전부 고정, 정상만 태그(기기×차수) 층화 셔플
→ 라운드로빈 인터리브 고정 순서의 prefix 로 자른다: bal40 ⊂ bal50 ⊂ bal60 ⊂ bal70 ⊂ 전부(ds_v8).
make_balance_v7.py 와 같은 방법(⑬·⑭ 원칙), 소스만 ds_v8. 기준선(전부 77.4%)은 v8 A/B 재사용.

산출: ds_v8bal{40,50,60,70}/ — train(정상 서브셋+결함 전부 심링크) · val/test(ds_v8 과 동일)
      · multihot.csv(ds_v8 사본). 서버( /data/kdh/field_cls )에서 실행.
"""
from __future__ import annotations

import os
import random
import shutil
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
BASE = "/data/kdh/field_cls"
SRC = os.path.join(BASE, "ds_v8")
SEED = 42
PCTS = {"bal40": 0.40, "bal50": 0.50, "bal60": 0.60, "bal70": 0.70}  # 정상 비율
CLASSES = ["burnthrough", "crack", "good", "overconvex", "porosity"]


def links(d):
    return sorted(os.listdir(d))


good_dir = os.path.join(SRC, "train", "good")
goods = links(good_dir)
n_defect = sum(len(links(os.path.join(SRC, "train", c))) for c in CLASSES if c != "good")
print(f"정상 {len(goods)} · 결함 {n_defect}")

# 태그(기기×차수) 층화 셔플 → 라운드로빈 → 고정 순서 (prefix 중첩 보장)
strata = defaultdict(list)
for f in goods:
    strata[f.split("_", 1)[0]].append(f)
rng = random.Random(SEED)
for k in sorted(strata):
    rng.shuffle(strata[k])
order = []
keys = sorted(strata)
i = 0
while any(strata[k] for k in keys):
    k = keys[i % len(keys)]
    if strata[k]:
        order.append(strata[k].pop())
    i += 1
assert len(order) == len(goods)

prev_set = None
for name in sorted(PCTS):  # bal40 → bal50 → bal60 → bal70 (중첩 검증 순)
    p = PCTS[name]
    n_good = int(n_defect * p / (1.0 - p) + 0.5)
    subset = order[:n_good]
    assert prev_set is None or prev_set.issubset(set(subset)), "중첩 깨짐"
    prev_set = set(subset)
    out = os.path.join(BASE, f"ds_v8{name}")
    if os.path.exists(out):
        shutil.rmtree(out)
    # train: 결함 전부 + 정상 서브셋 (ds_v8 심링크의 실제 타깃으로 재링크)
    for c in CLASSES:
        dst = os.path.join(out, "train", c)
        os.makedirs(dst)
        files = subset if c == "good" else links(os.path.join(SRC, "train", c))
        for f in files:
            os.symlink(os.path.realpath(os.path.join(SRC, "train", c, f)), os.path.join(dst, f))
    # val/test: ds_v8 과 동일 (내부 val 로더용)
    for split in ("val", "test"):
        if not os.path.isdir(os.path.join(SRC, split)):
            continue
        for c in CLASSES:
            dst = os.path.join(out, split, c)
            os.makedirs(dst)
            for f in links(os.path.join(SRC, split, c)):
                os.symlink(os.path.realpath(os.path.join(SRC, split, c, f)), os.path.join(dst, f))
    shutil.copy2(os.path.join(SRC, "multihot.csv"), os.path.join(out, "multihot.csv"))
    tot = n_good + n_defect
    print(f"{out}: train {tot} = 정상 {n_good}({n_good/tot*100:.1f}%, {n_good/n_defect:.2f}:1) + 결함 {n_defect}")
print("중첩 사슬 OK (bal40 ⊂ bal50 ⊂ bal60 ⊂ bal70 ⊂ 전부)")
