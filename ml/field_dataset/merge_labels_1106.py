# -*- coding: utf-8 -*-
"""9차 수집(11/6) 라벨 CSV 검증 + 합본 — 패키지 3개(갤럭시 RH 134 · dh RH 1,157 · sw LH 581).

사용법: python merge_labels_1106.py   (csv_1109/ 의 SOURCES 를 읽어 C:/data/field_20261106/labels_final_1106_1872.csv 생성)

9차 특이점
- 패키지당 라벨러 1명·CSV 1개(범위 병합 없음) — 합본 = 검증 + package 열 붙여 연결.
- 도구 내보내기 의미론: **없는 행 = 라벨러가 비운(삭제한) 작업** — 백필하지 않고 보고만 한다(11-03 교훈).
- 라벨 정리 규칙(10-30 팀장): label == label2 → label2 비움 · label == 정상이고 label2 가 결함 → label2 를
  메인으로 승격. label3 은 label·label2 와 중복이면 비운다(v3.2 의 추가 결함 2).
- '기타' 라벨은 그대로 싣는다(11/9 팀장: 직접 보며 확인 예정).
- 수용률(참고 지표): 프리필 CSV 와 박스·자르기 JSON 비교, labeler 가 모델명인 행 = 미검수.
"""
from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter

ROOT = r"C:/data/field_20261106"
SRC_DIR = os.path.join(ROOT, "csv_1109")
PREFILL = "labels_model_v4_s480_e30_seed2026.csv"
# (라벨 CSV, 패키지 폴더)
PAIRS = [
    ("labels_김대호_gs.csv", "labeling_galaxy25_RH_gs_1106"),
    ("labels_김광수.csv", "labeling_iphone13_RH_dh_1106"),
    ("labels_신성우.csv", "labeling_iphone13pro_LH_sw_1106"),
]
DEFECTS = {"기공", "크레이터 크랙", "용락", "과볼록", "작업 누락", "편용접", "오버랩"}
ALLOWED = DEFECTS | {"정상", "라벨", "비드가 아닌 것", "삭제 요망", "기타"}
FIELDS = ["package", "id", "file", "label", "label2", "label3", "memo", "boxes", "crop", "labeler", "source"]
OUT = os.path.join(ROOT, "labels_final_1106_1872.csv")


def load_items(pkg):
    s = open(os.path.join(ROOT, pkg, "items.js"), encoding="utf-8").read()
    items = json.loads(re.search(r"const ITEMS = (\[.*?\]);", s, re.S).group(1))
    return {int(it["id"]): it["file"] for it in items}


def canon(j):
    """JSON 문자열을 비교용 정규형으로 (파싱 실패는 None)."""
    if not j:
        return None
    try:
        return json.dumps(json.loads(j))
    except Exception:
        return None


def main():
    problems = []
    merged = []
    for src, pkg in PAIRS:
        items = load_items(pkg)
        prefill = {}
        with open(os.path.join(ROOT, pkg, PREFILL), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                prefill[int(r["id"])] = (canon(r["boxes"]), canon(r["crop"]))

        rows, dup, mismatch, json_err, bad_label, unlabeled = {}, [], [], [], [], []
        with open(os.path.join(SRC_DIR, src), encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for r in reader:
                iid = int(r["id"])
                fname = (r.get("file") or "").strip()
                if iid in rows:
                    dup.append(iid)
                    continue
                if items.get(iid) != fname:
                    mismatch.append((iid, fname))
                    continue
                row = {k: (r.get(k) or "").strip() for k in ("label", "label2", "label3", "memo", "boxes", "crop", "labeler")}
                for k in ("boxes", "crop"):
                    if row[k] and canon(row[k]) is None:
                        json_err.append((iid, k))
                for k in ("label", "label2", "label3"):
                    if row[k] and row[k] not in ALLOWED:
                        bad_label.append((iid, k, row[k]))
                if not row["label"]:
                    unlabeled.append(iid)
                rows[iid] = row

        missing = sorted(set(items) - set(rows))          # 없는 행 = 라벨러가 비운 작업
        # 라벨 정리 규칙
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

        # 수용률(참고): 사람 행 중 프리필 대비 박스/자르기 수정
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

        print("=== %s ← %s ===" % (pkg, src))
        print("  패키지 %d장 · 행 %d · 없는 행(라벨러 삭제 의미) %d %s" % (
            len(items), len(rows), len(missing), missing[:20] if missing else ""))
        print("  중복 id %d %s · id-파일명 불일치 %d %s · JSON 오류 %d %s" % (
            len(dup), dup[:5], len(mismatch), mismatch[:5], len(json_err), json_err[:5]))
        print("  허용 외 라벨 %d %s · 라벨 빈칸 %d %s" % (
            len(bad_label), bad_label[:5], len(unlabeled), unlabeled[:10]))
        print("  미검수(모델 labeler) 행 %d · 정리 규칙 적용 %s" % (model_rows, dict(rule) or "없음"))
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
                           **rows[iid], "source": src})

    print()
    if problems:
        print("⚠️ 문제 %d건 — 합본 파일을 쓰지 않는다:" % len(problems))
        for p in problems:
            print("  -", p)
        raise SystemExit(1)

    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(merged)
    print("합본 %d행 → %s" % (len(merged), OUT))


if __name__ == "__main__":
    main()
