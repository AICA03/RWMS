# -*- coding: utf-8 -*-
"""10차 수집(11/9) 라벨 CSV 검증 + 합본 — 패키지 3개(dh RH 1,071 · sw LH 178 · 갤럭시 LH 277).

사용법: python merge_labels_1109.py   (csv_1111/ 의 SOURCES 를 읽어 C:/data/field_20261109/labels_final_1109_<행수>.csv 생성)

9차판(merge_labels_1106.py)과 다른 점
- **dh 패키지는 라벨러 2명이 번호 범위로 나눠 작업**(신성우 1~598 · 김광수 599~1071). 각 CSV 에는 프리필을
  불러온 전 범위 행이 들어 있으므로 **자기 범위의 행만** 쓴다(범위 주인 파일이 정본 — 7차 11/3 규칙).
  범위 밖에서 사람이 손댄 행은 싣지 않고 보고만 한다.
- 도구 내보내기 의미론은 그대로: **범위 안에 없는 행 = 라벨러가 비운(삭제한) 작업** — 백필하지 않는다.
- 라벨 정리 규칙·수용률 계산·출력 스키마는 9차판과 같다.
"""
from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter

ROOT = r"C:/data/field_20261109"
SRC_DIR = os.path.join(ROOT, "csv_1111")
PREFILL = "labels_model_v4_s480_e30_seed2026.csv"
# 패키지 폴더 → [(라벨 CSV, 범위 시작, 범위 끝)]
PAIRS = [
    ("labeling_iphone13_RH_dh_1109", [("labels_신성우_DH_1-598.csv", 1, 598), ("labels_김광수_599_1071.csv", 599, 1071)]),
    ("labeling_iphone13pro_LH_sw_1109", [("labels_신성우_13pro_1-178.csv", 1, 178)]),
    ("labeling_galaxy25_LH_gs_1109", [("labels_김광수1_277.csv", 1, 277)]),
]
DEFECTS = {"기공", "크레이터 크랙", "용락", "과볼록", "작업 누락", "편용접", "오버랩"}
ALLOWED = DEFECTS | {"정상", "라벨", "비드가 아닌 것", "삭제 요망", "기타"}
FIELDS = ["package", "id", "file", "label", "label2", "label3", "memo", "boxes", "crop", "labeler", "source"]


def load_items(pkg):
    s = open(os.path.join(ROOT, pkg, "items.js"), encoding="utf-8").read()
    items = json.loads(re.search(r"const ITEMS = (\[.*?\]);", s, re.S).group(1))
    return {int(it["id"]): it["file"] for it in items}


def canon(j):
    """JSON 문자열을 비교용 정규형으로 (파싱 실패는 None).

    숫자는 전부 float 로 맞춘다 — 도구(JS)는 0.0 을 0 으로 내보내고 프리필(파이썬)은 0.0 으로 써서,
    그대로 비교하면 값이 0 인 좌표가 든 행이 전부 "수정됨"으로 잡힌다(9차판의 수용률이 이 때문에 부풀었다).
    """
    def norm(v):
        if isinstance(v, list):
            return [norm(x) for x in v]
        return round(float(v), 4) if isinstance(v, (int, float)) else v

    if not j:
        return None
    try:
        return json.dumps(norm(json.loads(j)))
    except Exception:
        return None


def main():
    problems = []
    merged = []
    for pkg, sources in PAIRS:
        items = load_items(pkg)
        prefill = {}
        with open(os.path.join(ROOT, pkg, PREFILL), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                prefill[int(r["id"])] = (canon(r["boxes"]), canon(r["crop"]))
        assert sorted(i for _, lo, hi in sources for i in range(lo, hi + 1)) == sorted(items), "범위 합이 패키지와 다르다"

        rows, src_of, dup, mismatch, json_err, bad_label, unlabeled, outside = {}, {}, [], [], [], [], [], []
        for src, lo, hi in sources:
            n_file = 0
            with open(os.path.join(SRC_DIR, src), encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    n_file += 1
                    iid = int(r["id"])
                    fname = (r.get("file") or "").strip()
                    row = {k: (r.get(k) or "").strip() for k in ("label", "label2", "label3", "memo", "boxes", "crop", "labeler")}
                    if not lo <= iid <= hi:
                        # 범위 밖: 프리필 그대로(모델 행)면 무시, 사람이 손댄 흔적이 있으면 보고만
                        touched = row["label"] or (row["labeler"] and not row["labeler"].startswith("모델")) \
                            or (iid in prefill and (canon(row["boxes"]), canon(row["crop"])) != prefill[iid])
                        if touched:
                            outside.append((src, iid, row["label"], row["labeler"]))
                        continue
                    if iid in rows:
                        dup.append(iid)
                        continue
                    if items.get(iid) != fname:
                        mismatch.append((iid, fname))
                        continue
                    for k in ("boxes", "crop"):
                        if row[k] and canon(row[k]) is None:
                            json_err.append((iid, k))
                    for k in ("label", "label2", "label3"):
                        if row[k] and row[k] not in ALLOWED:
                            bad_label.append((iid, k, row[k]))
                    if not row["label"]:
                        unlabeled.append(iid)
                    rows[iid] = row
                    src_of[iid] = src
            print("  (%s: 파일 %d행 · 범위 %d~%d)" % (src, n_file, lo, hi))

        missing = sorted(set(items) - set(rows))          # 없는 행 = 라벨러가 비운 작업
        rule = Counter()
        for iid, r in rows.items():
            if r["label2"] and r["label2"] == r["label"]:
                r["label2"] = ""
                rule["label2==label 비움"] += 1
            if r["label"] == "정상" and r["label2"] in DEFECTS:
                r["label"], r["label2"] = r["label2"], ""
                rule["정상+결함 승격"] += 1
            if r["label3"] and r["label3"] in (r["label"], r["label2"]):
                r["label3"] = ""
                rule["label3 중복 비움"] += 1

        human = [iid for iid, r in rows.items() if r["labeler"] and not r["labeler"].startswith("모델")]
        model_rows = len(rows) - len(human)
        box_mod = crop_mod = with_pf = 0
        for iid in human:
            if iid not in prefill:
                continue
            with_pf += 1
            if canon(rows[iid]["boxes"]) != prefill[iid][0]:
                box_mod += 1
            if canon(rows[iid]["crop"]) != prefill[iid][1]:
                crop_mod += 1

        dist = Counter(r["label"] for r in rows.values())
        aux = Counter()
        for r in rows.values():
            for k in ("label2", "label3"):
                if r[k]:
                    aux[r[k]] += 1
        by_labeler = Counter(r["labeler"] for r in rows.values())

        print("=== %s ===" % pkg)
        print("  패키지 %d장 · 행 %d · 없는 행(라벨러 삭제 의미) %d %s" % (
            len(items), len(rows), len(missing), missing[:30] if missing else ""))
        print("  중복 id %d %s · id-파일명 불일치 %d %s · JSON 오류 %d %s" % (
            len(dup), dup[:5], len(mismatch), mismatch[:5], len(json_err), json_err[:5]))
        print("  허용 외 라벨 %d %s · 라벨 빈칸 %d %s" % (
            len(bad_label), bad_label[:5], len(unlabeled), unlabeled[:20]))
        print("  범위 밖에서 사람이 손댄 행(미반영·보고만) %d %s" % (len(outside), outside[:12]))
        print("  labeler 분포 %s · 미검수(모델 labeler) 행 %d · 정리 규칙 적용 %s" % (
            dict(by_labeler), model_rows, dict(rule) or "없음"))
        if with_pf:
            print("  수용률(사람 행 %d 중 프리필 대조 %d): 박스 수정 %d(%.1f%%) · 자르기 수정 %d(%.1f%%)" % (
                len(human), with_pf, box_mod, 100.0 * box_mod / with_pf, crop_mod, 100.0 * crop_mod / with_pf))
        print("  주 라벨 분포:", dict(dist.most_common()))
        print("  보조(label2+label3) 분포:", dict(aux.most_common()) or "없음")

        for name, n in [("중복 id", dup), ("id-파일명 불일치", mismatch), ("JSON 오류", json_err),
                        ("허용 외 라벨", bad_label), ("라벨 빈칸", unlabeled)]:
            if n:
                problems.append("%s: %s %d건" % (pkg, name, len(n)))
        if missing:
            problems.append("%s: 없는 행 %d건(삭제 의도인지 확인 필요)" % (pkg, len(missing)))

        for iid in sorted(rows):
            merged.append({"package": pkg.replace("labeling_", ""), "id": iid, "file": items[iid],
                           **rows[iid], "source": src_of[iid]})

    print()
    if problems:
        print("⚠️ 문제 %d건 — 합본 파일을 쓰지 않는다:" % len(problems))
        for p in problems:
            print("  -", p)
        raise SystemExit(1)

    out = os.path.join(ROOT, "labels_final_1109_%d.csv" % len(merged))
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(merged)
    print("합본 %d행 → %s" % (len(merged), out))


if __name__ == "__main__":
    main()
