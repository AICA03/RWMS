# -*- coding: utf-8 -*-
"""정상:결함 비율 스캔 데이터셋 — v23456 · 5클래스(작업 누락·편용접 제외) · 중첩 사슬 5점 (11/5 팀장 승인).

보고서 ⑧⑨(v234 비율 스캔)와 같은 방법: 결함은 전부 고정하고 정상만 source(기기·차수) 층화
셔플 prefix 로 뽑는다. 레벨이 오를수록 집합이 포함 관계(50 ⊂ 60 ⊂ 66 ⊂ 75 ⊂ 80=전부)가
되도록 쿼터를 증분 배분(최대 잔여법)한다 — 레벨 간 차이가 "뺀 이미지"만으로 설명된다.

레벨(정상:결함 → 정상 장수): 50%=1:1(990) · 60%=1.5:1(1,485) · 66⅔%=2:1(1,980) ·
75%=3:1(2,970) · 80%=전부(3,964 = 4.0:1). val 은 전 레벨 공통 — 제외 2클래스(작업 누락 4·
편용접 2)를 뺀 624장(정상 461 + 결함 163). 클래스 폴더는 데이터에 실재하는 5개만 만든다
(빈 폴더가 nc 에 섞이는 ultralytics 함정 — 10/30 v23456 8클래스 사고 참조).

사용법 (ncloud): cd /data/kdh/field_cls && python3 make_balance_v23456.py   # 멱등
"""
from __future__ import annotations

import csv
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from field_labels import GOOD, LABEL_TO_CLASS  # noqa: E402

BASE = os.environ.get("BAL_BASE", "/data/kdh/field_cls")
SRC = os.path.join(BASE, "dataset_v23456")   # assemble_manifest_root.py 산출(매니페스트+심링크)
EXCLUDE = {"작업 누락", "편용접"}
SEED_TAG = "balv23456:42"
LEVELS = [(50, 990), (60, 1485), (66, 1980), (75, 2970), (80, None)]  # (태그, 목표 정상 수) · None=전부
EXPECT = {"train_defect": 990, "train_good": 3964, "val_total": 624, "val_good": 461}
CLASSES5 = {"good", "porosity", "crack", "burnthrough", "overconvex"}


def load_rows(split):
    rows = []
    with open(os.path.join(SRC, "%s_manifest.csv" % split), encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            label = r["label"].strip()
            if label in EXCLUDE:
                continue
            cls = LABEL_TO_CLASS.get(label)
            if cls is None:
                continue
            rows.append({"file": r["file"], "source": (r.get("source") or "").strip(), "cls": cls})
    return rows


def link(row, split, out_root):
    src = os.path.join(SRC, split, "images", row["file"])
    if not os.path.isfile(src):
        raise FileNotFoundError(src)
    dst = os.path.join(out_root, split, row["cls"], row["file"])
    if not os.path.lexists(dst):
        os.symlink(os.path.abspath(src), dst)


def largest_remainder(base, need, weight, cap):
    """base 에서 need 개를 weight 비례로 더하되 cap 을 넘지 않는다 (make_balance_sets2 와 동일)."""
    q = dict(base)
    total_w = sum(weight.values())
    if total_w <= 0:
        raise SystemExit("가중치 0 — 증분 여지가 없다")
    rema, used = [], 0
    for k in sorted(weight):
        w = weight[k]
        exact = need * w / float(total_w)
        add = int(exact)
        add = min(add, cap[k] - q[k])
        q[k] += add
        used += add
        rema.append((exact - int(exact), k))
    rema.sort(reverse=True)
    i = 0
    while used < need and i < len(rema) * 2:
        k = rema[i % len(rema)][1]
        if q[k] < cap[k]:
            q[k] += 1
            used += 1
        i += 1
    if used != need:
        raise SystemExit("배분 실패: need %d, used %d" % (need, used))
    return q


def main():
    train = load_rows("train")
    val = load_rows("val")
    defects = [r for r in train if r["cls"] != GOOD]
    goods = [r for r in train if r["cls"] == GOOD]

    present = {r["cls"] for r in train} | {r["cls"] for r in val}
    assert present == CLASSES5, "클래스 집합 불일치: %s" % sorted(present)
    assert len(defects) == EXPECT["train_defect"], "train 결함 %d (기대 %d)" % (len(defects), EXPECT["train_defect"])
    assert len(goods) == EXPECT["train_good"], "train 정상 %d (기대 %d)" % (len(goods), EXPECT["train_good"])
    n_val_good = sum(1 for r in val if r["cls"] == GOOD)
    assert len(val) == EXPECT["val_total"] and n_val_good == EXPECT["val_good"], \
        "val %d(정상 %d) — 기대 %d(%d)" % (len(val), n_val_good, EXPECT["val_total"], EXPECT["val_good"])
    print("입력 검증 통과: train 정상 %d + 결함 %d · val %d(정상 %d)"
          % (len(goods), len(defects), len(val), n_val_good))

    strata = {}
    for r in goods:
        strata.setdefault(r["source"], []).append(r)
    for k in strata:
        strata[k].sort(key=lambda r: r["file"])
        random.Random("%s:%s" % (SEED_TAG, k)).shuffle(strata[k])
    size = {k: len(v) for k, v in strata.items()}

    prev_q = {k: 0 for k in strata}
    prev_total = 0
    prev_set = set()
    for tag, target in LEVELS:
        if target is None:
            q = dict(size)
        else:
            weight = {k: size[k] - prev_q[k] for k in strata}
            q = largest_remainder(prev_q, target - prev_total, weight, size)
        picked = [r for k in sorted(strata) for r in strata[k][: q[k]]]
        new_set = {r["file"] for r in picked}
        assert prev_set <= new_set, "중첩 깨짐 bal%d" % tag

        out_root = os.path.join(BASE, "ds_v23456bal%d" % tag)
        sel = defects + picked
        for split in ("train", "val"):
            for cls in sorted(CLASSES5):
                os.makedirs(os.path.join(out_root, split, cls), exist_ok=True)
        for r in sel:
            link(r, "train", out_root)
        for r in val:
            link(r, "val", out_root)
        csv_path = os.path.join(BASE, "balance_v23456_train_%d.csv" % tag)
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["file", "source", "cls"])
            w.writeheader()
            for r in sorted(sel, key=lambda r: r["file"]):
                w.writerow(r)
        n_good = len(picked)
        print("bal%d: train %d = 정상 %d(%.1f%%, %s:1) + 결함 %d" % (
            tag, len(sel), n_good, 100.0 * n_good / len(sel),
            ("%.2f" % (n_good / float(len(defects)))).rstrip("0").rstrip("."), len(defects)))
        with open(os.path.join(out_root, "build_stats.json"), "w", encoding="utf-8") as f:
            json.dump({"tag": tag, "train_total": len(sel), "good": n_good,
                       "defect": len(defects), "val_total": len(val),
                       "excluded_labels": sorted(EXCLUDE), "quota": q},
                      f, ensure_ascii=False, indent=1)
        prev_q = q
        prev_total = n_good
        prev_set = new_set

    # 중첩 사슬 최종 확인 (CSV 재독)
    sets = []
    for tag, _ in LEVELS:
        with open(os.path.join(BASE, "balance_v23456_train_%d.csv" % tag), encoding="utf-8-sig") as f:
            sets.append({r["file"] for r in csv.DictReader(f)})
    for a, b in zip(sets, sets[1:]):
        assert a <= b, "최종 중첩 검증 실패"
    print("중첩 사슬 검증: 50 ⊂ 60 ⊂ 66 ⊂ 75 ⊂ 80 OK")


if __name__ == "__main__":
    main()
