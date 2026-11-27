# -*- coding: utf-8 -*-
"""비율 스캔 증분 — 3.5:1(bal78, 정상 3,465) 1점 추가 (11/5 밤 팀장 지시).

make_balance_sets2.py 선례: 기존 사슬을 바꾸지 않도록 **q75 를 출발점으로 증분만 배분**한다
→ 75 ⊂ 78 ⊂ 80(전부). 레벨을 make_balance_v23456.py 의 LEVELS 에 끼워 넣으면 최대
잔여법 반올림이 달라져 기존 bal75 구성이 바뀔 수 있으므로 별도 스크립트다.
생성 전에 기존 bal75 CSV 재현(셔플 prefix 일치)을 검증하고, 불일치면 중단한다.

사용법 (ncloud): cd /data/kdh/field_cls && python3 make_balance_v23456b.py   # 멱등
"""
from __future__ import annotations

import csv
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from field_labels import GOOD  # noqa: E402
from make_balance_v23456 import (  # noqa: E402
    BASE, CLASSES5, SEED_TAG, largest_remainder, link, load_rows,
)

TAG, TARGET = 78, 3465  # 3.5:1 × 결함 990 → 정상 77.8%


def main():
    train = load_rows("train")
    val = load_rows("val")
    defects = [r for r in train if r["cls"] != GOOD]
    goods = [r for r in train if r["cls"] == GOOD]
    assert len(defects) == 990 and len(goods) == 3964 and len(val) == 624, \
        (len(defects), len(goods), len(val))

    strata = {}
    for r in goods:
        strata.setdefault(r["source"], []).append(r)
    for k in strata:
        strata[k].sort(key=lambda r: r["file"])
        random.Random("%s:%s" % (SEED_TAG, k)).shuffle(strata[k])
    size = {k: len(v) for k, v in strata.items()}

    q75 = json.load(open(os.path.join(BASE, "ds_v23456bal75", "build_stats.json"),
                         encoding="utf-8"))["quota"]
    regen = {r["file"] for k, rows in strata.items() for r in rows[: q75[k]]}
    exist = {r["file"] for r in csv.DictReader(
        open(os.path.join(BASE, "balance_v23456_train_75.csv"), encoding="utf-8-sig"))
        if r["cls"] == "good"}
    if regen != exist:
        raise SystemExit("bal75 재현 불일치 (%d vs %d) — 셔플 재현 실패, 중단"
                         % (len(regen), len(exist)))
    print("bal75 재현 검증 통과 (정상 %d)" % len(exist))

    weight = {k: size[k] - q75[k] for k in strata}
    q = largest_remainder(q75, TARGET - sum(q75.values()), weight, size)
    picked = [r for k in sorted(strata) for r in strata[k][: q[k]]]
    new_set = {r["file"] for r in picked}
    assert len(picked) == TARGET and regen <= new_set, "중첩 깨짐"

    out_root = os.path.join(BASE, "ds_v23456bal%d" % TAG)
    sel = defects + picked
    for split in ("train", "val"):
        for cls in sorted(CLASSES5):
            os.makedirs(os.path.join(out_root, split, cls), exist_ok=True)
    for r in sel:
        link(r, "train", out_root)
    for r in val:
        link(r, "val", out_root)
    with open(os.path.join(BASE, "balance_v23456_train_%d.csv" % TAG), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["file", "source", "cls"])
        w.writeheader()
        for r in sorted(sel, key=lambda r: r["file"]):
            w.writerow(r)
    with open(os.path.join(out_root, "build_stats.json"), "w", encoding="utf-8") as f:
        json.dump({"tag": TAG, "train_total": len(sel), "good": len(picked),
                   "defect": len(defects), "val_total": len(val),
                   "excluded_labels": ["작업 누락", "편용접"], "quota": q},
                  f, ensure_ascii=False, indent=1)
    print("bal%d: train %d = 정상 %d(%.1f%%, 3.5:1) + 결함 %d · 중첩 75 ⊂ 78 ⊂ 전부 OK"
          % (TAG, len(sel), len(picked), 100.0 * len(picked) / len(sel), len(defects)))


if __name__ == "__main__":
    main()
