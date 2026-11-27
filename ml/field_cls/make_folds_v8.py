# -*- coding: utf-8 -*-
"""v8 train 5-fold 분할 — 라벨 검수용 교차 스크리닝 (11/9 팀장 지시).

규칙(팀장): 그룹(부품)을 먼저 k=5에 균등 분배(셔플 seed 42 → 라운드로빈),
낱장(부품 크기 1 또는 part_no 없음)은 랜덤 분할(셔플 → 라운드로빈).
val/test는 건드리지 않는다. 산출: folds_v8_k5.csv (file,fold — 추출 파일명 기준).
"""
from __future__ import annotations

import csv
import os
import random
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
K = 5
SEED = 42
MASTER = r"C:\data\dataset_v8_master.csv"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "folds_v8_k5.csv")
TAG = {
    "labeling_dslr_dahye": "dslr2", "labeling_iphone13_somin": "sm2",
    "labeling_iphone13pro_sungwoo": "sw2",
    "labeling_galaxy_s25_gs_1020": "gx3", "labeling_galaxy_s25_gs_boryu_1020": "gx3b",
    "labeling_iphone13pro_sungwoo_1020": "sw3", "labeling_iphone13pro_sungwoo_boryu_1020": "sw3b",
    "labeling_iphone13_dh_1022": "dh4", "labeling_galaxy_s25_gs_1022": "gx4", "labeling_pegijang_1022": "pg4",
    "labeling_iphone13_dh_1027": "dh5", "labeling_galaxy25_gs_1027": "gx5", "labeling_폐기장_1027": "pg5",
    "labeling_iphone13_dh_1029": "dh6", "labeling_galaxy25_gs_1029v2": "gx6", "labeling_폐기장_1029": "pg6",
    "labeling_iphone13_dh_1102": "dh7", "labeling_iphone13pro_sw_1102": "sw7",
    "labeling_iphone13_dh_1103": "dh8", "labeling_iphone13pro_sw_1103": "sw8",
    "labeling_폐기장_1103": "pg8",
}

rows = [r for r in csv.DictReader(open(MASTER, encoding="utf-8-sig")) if r["split"] == "train"]
by_part = defaultdict(list)
singles = []
for r in rows:
    ext = "%s_%04d.jpg" % (TAG[r["package"]], int(r["id"]))
    p = r["part_no"].strip()
    if p:
        by_part[p].append((ext, r["label"]))
    else:
        singles.append((ext, r["label"]))

groups = []
for p in sorted(by_part):
    if len(by_part[p]) >= 2:
        groups.append((p, by_part[p]))
    else:
        singles.extend(by_part[p])

rng = random.Random(SEED)
rng.shuffle(groups)
rng.shuffle(singles)

fold_of = {}
for i, (p, items) in enumerate(groups):
    for ext, _ in items:
        fold_of[ext] = i % K
for i, (ext, _) in enumerate(singles):
    fold_of[ext] = i % K
assert len(fold_of) == len(rows)

with open(OUT, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "fold"])
    for ext in sorted(fold_of):
        w.writerow([ext, fold_of[ext]])

print(f"train {len(rows)} = 그룹 {len(groups)}개({sum(len(g[1]) for g in groups)}장) + 낱장 {len(singles)}장 → {OUT}")
for k in range(K):
    cnt = Counter(lab for (p, items) in groups for (ext, lab) in items if fold_of[ext] == k)
    cnt.update(lab for ext, lab in singles if fold_of[ext] == k)
    tot = sum(cnt.values())
    print(f"fold {k}: {tot}장 · " + " · ".join(f"{c} {n}" for c, n in cnt.most_common()))
