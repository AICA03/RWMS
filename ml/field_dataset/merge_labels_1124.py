# -*- coding: utf-8 -*-
"""12차 수집(11/24) 라벨 CSV 합본 — 그룹핑 입력용(태그 · 삭제 요망 · 비드 아님 포함 전 사진). 패키지 2개(dh RH 1,372 · sw LH 815).

사용법: python merge_labels_1124.py   (csv_1125/ 를 읽어 C:/data/field_20261124/labels_final_1124_<행수>.csv 생성)

11차판(merge_labels_1111.py)과 다른 점
- **병합 규칙은 실험 ② 학습셋을 만든 ml/field_cls/make_dataset_v12_cls.py 의 merge() 를 그대로 가져다 쓴다**(11/25) —
  사람 행이 모델 행을 이기고, 사람끼리는 뒤 파일(광수 · 11/25 팀장 "광수 파일 우선")이 이긴다. 합본 라벨이 이미 학습에 들어간
  dataset_v12add 매니페스트와 어긋나지 않게 하려는 것이고, 마지막에 두 쪽 라벨을 전수 대조한다.
- 그래서 11차판의 정리 규칙(label2==label 비움 · 정상+결함 승격)은 적용하지 않고 해당 건수만 보고한다.
- dh 는 범위 분담(신성우 1~1000 · 김광수 995~1372)이다. 각 CSV 에서 빠진 행이 범위 주인 쪽에서 빠진 것인지 확인한다
  (없는 행 = 라벨러가 지운 작업 — 주인 범위 안에서 빠졌으면 다른 파일 행으로 채워지면 안 된다).
- 메모의 「[모델] …」는 프리필이 넣은 글이라 프리필 메모와 같은 앞부분을 떼고 사람 글만 남긴다(11차와 같음).
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "field_cls"))
from make_dataset_v12_cls import CSV_DIR, DATA, PKG, merge  # noqa: E402

PREFILL_DIR = os.path.join(DATA, "prefill_cls_Bocaug2nocrop_ens3_hflip")
PREFILL = "labels_model_v9_11n_s480_e30_seed2026_cls_Bocaug2nocrop_ens3_hflip.csv"
# 패키지 → 라벨 CSV 별 범위(주인 범위 안에서 빠진 행 검사용)
RANGES = {
    "labeling_iphone13_RH_dh_1124": {"labels_신성우_RH_dh_1-1000.csv": (1, 1000), "labels_김광수_995_1372.csv": (995, 1372)},
    "labeling_iphone13pro_LH_sw_1124": {"labels_김광수_1_815.csv": (1, 815)},
}
DEFECTS = {"기공", "크레이터 크랙", "용락", "과볼록", "작업 누락", "편용접", "오버랩"}
ALLOWED = DEFECTS | {"정상", "라벨", "비드가 아닌 것", "삭제 요망", "기타"}
FIELDS = ["package", "id", "file", "label", "label2", "label3", "memo", "boxes", "crop", "labeler", "source"]
MANIFEST = "C:/data/dataset_v12add/all/train_manifest.csv"


def load_items(pkg):
    s = open(os.path.join(DATA, pkg, "items.js"), encoding="utf-8").read()
    items = json.loads(re.search(r"const ITEMS = (\[.*?\]);", s, re.S).group(1))
    return {int(it["id"]): it["file"] for it in items}


def main():
    problems, merged = [], []
    for pkg, (tag, folder, files) in PKG.items():
        items = load_items(pkg)
        _, _, rows, rep = merge(pkg)
        src_of = {}
        for name in files:   # merge() 와 같은 순서로 다시 읽어 행마다 이긴 파일 이름을 남긴다
            with open(os.path.join(CSV_DIR, name), encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    if rows[int(r["id"])] is not None and rows[int(r["id"])] == r:
                        src_of[int(r["id"])] = name
        hole = []
        for name, (lo, hi) in RANGES[pkg].items():
            with open(os.path.join(CSV_DIR, name), encoding="utf-8-sig", newline="") as f:
                have = {int(r["id"]) for r in csv.DictReader(f)}
            hole += [(name, i) for i in range(lo, hi + 1) if i not in have]
        prefill = {}
        with open(os.path.join(PREFILL_DIR, folder, PREFILL), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                prefill[int(r["id"])] = r["memo"].strip()

        missing = sorted(set(items) - set(rows))
        mismatch = [(i, r["file"]) for i, r in rows.items() if items.get(i) != r["file"].strip()]
        bad_label = [(i, k, r[k]) for i, r in rows.items() for k in ("label", "label2", "label3")
                     if r[k].strip() and r[k].strip() not in ALLOWED]
        unlabeled = [i for i, r in rows.items() if not r["label"].strip()]
        human_memo, note = [], Counter()
        for i in sorted(rows):
            r = {k: (rows[i].get(k) or "").strip() for k in FIELDS[3:-1]}
            pf = prefill.get(i, "")
            if pf and r["memo"].startswith(pf):
                r["memo"] = r["memo"][len(pf):].strip()
            if r["memo"]:
                human_memo.append((i, r["memo"]))
            note["label2==label"] += bool(r["label2"]) and r["label2"] == r["label"]
            note["정상+결함"] += r["label"] == "정상" and r["label2"] in DEFECTS
            merged.append({"package": pkg.replace("labeling_", ""), "id": i, "file": items[i], **r, "source": src_of[i]})

        print("=== %s ===" % pkg)
        print("  패키지 %d장 · 합본 %d행 · 병합 %s · 빠진 행 %d %s" % (len(items), len(rows), dict(rep), len(missing), missing[:20]))
        print("  주인 범위 안에서 빠진 행 %d %s · id-파일명 불일치 %d · 허용 외 라벨 %d %s · 라벨 빈칸 %d" % (
            len(hole), hole[:10], len(mismatch), len(bad_label), bad_label[:5], len(unlabeled)))
        print("  labeler %s · 이긴 파일 %s" % (dict(Counter(r["labeler"].split("(")[0] for r in rows.values())),
                                            dict(Counter(src_of.values()))))
        print("  주 라벨 %s" % dict(Counter(r["label"] for r in rows.values()).most_common()))
        print("  11차판 정리 규칙 해당(적용 안 함) %s · 사람이 적은 메모 %d건 %s" % (dict(note), len(human_memo), human_memo[:20]))
        for name, n in [("빠진 행", missing), ("주인 범위 안 빠진 행", hole), ("id-파일명 불일치", mismatch),
                        ("허용 외 라벨", bad_label), ("라벨 빈칸", unlabeled)]:
            if n:
                problems.append("%s: %s %d건" % (pkg, name, len(n)))

    # 학습에 들어간 dataset_v12add 매니페스트와 라벨 전수 대조
    final = {(m["package"], m["id"]): m for m in merged}
    diff = n_man = 0
    with open(MANIFEST, encoding="utf-8-sig", newline="") as f:
        for m in csv.DictReader(f):
            n_man += 1
            r = final[(m["package"].replace("labeling_", ""), int(m["id"]))]
            diff += (r["label"], r["label2"], r["label3"], r["file"]) != (m["label"], m["label2"], m["label3"], m["orig_file"])
    print("\n학습 매니페스트 대조: %d행 중 라벨 · 파일 다름 %d" % (n_man, diff))
    if diff:
        problems.append("매니페스트와 다름 %d건" % diff)

    if problems:
        print("⚠️ 문제 %d건 — 합본 파일을 쓰지 않는다:" % len(problems))
        for p in problems:
            print("  -", p)
        raise SystemExit(1)
    out = os.path.join(DATA, "labels_final_1124_%d.csv" % len(merged))
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(merged)
    print("합본 %d행 → %s" % (len(merged), out))


if __name__ == "__main__":
    main()
