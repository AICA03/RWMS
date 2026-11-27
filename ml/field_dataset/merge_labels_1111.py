# -*- coding: utf-8 -*-
"""11차 수집(11/11) 라벨 CSV 검증 + 합본 — 패키지 2개(dh RH 790 · sw LH 704).

사용법: python merge_labels_1111.py   (csv_1112/ 의 SOURCES 를 읽어 C:/data/field_20261111/labels_final_1111_<행수>.csv 생성)

10차판(merge_labels_1109.py)과 다른 점
- **프리필에 라벨이 들어 있다**(11/12 팀장 결정 — 박스·자르기는 BB v9, 주·보조 라벨은 분류 모델 v8c B s2026).
  프리필 기준 파일은 패키지 폴더의 labels_model_v9_11n_s480_e30_seed2026_cls_v8cB_s2026.csv 다.
- 그래서 **labeler 가 모델로 남은 행에도 라벨이 있다.** 공지 지침이 「맞으면 그대로 두고 다음 장」이므로 손대지 않은
  행은 모델 제안을 받아들인 것으로 싣고(11/11 재검의 미접촉 = 수용 결정과 같은 근거), 건수만 보고한다.
  사람이 본 것과 안 본 것을 CSV 로는 가를 수 없다는 한계가 남는다.
- 메모의 「[모델] 기공 87% · …」는 프리필이 넣은 글이다. 합본에서는 프리필 메모와 같은 앞부분을 떼고 사람이 덧붙인
  글만 남긴다(모델 점수는 _보관/prefill_cls_v8cB_s2026/ 의 cls_probs CSV 에 있다).
- 수용률은 박스·자르기에 더해 **라벨 일치**(모델 제안 주 라벨 = 최종 주 라벨)도 센다. 박스·자르기는 v9 가 새 기준선이다.
- 패키지당 라벨러 1명·CSV 1개(범위 병합 없음). 도구 내보내기 의미론은 그대로: 없는 행 = 라벨러가 비운 작업, 백필 금지.
"""
from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter

ROOT = r"C:/data/field_20261111"
SRC_DIR = os.path.join(ROOT, "csv_1112")
PREFILL = "labels_model_v9_11n_s480_e30_seed2026_cls_v8cB_s2026.csv"
# 패키지 폴더 → [(라벨 CSV, 범위 시작, 범위 끝)]
PAIRS = [
    ("labeling_iphone13_RH_dh_1111", [("labels_김광수_1_790.csv", 1, 790)]),
    ("labeling_iphone13pro_LH_sw_1111", [("labels_신성우_LH_sw_1-704.csv", 1, 704)]),
]
DEFECTS = {"기공", "크레이터 크랙", "용락", "과볼록", "작업 누락", "편용접", "오버랩"}
ALLOWED = DEFECTS | {"정상", "라벨", "비드가 아닌 것", "삭제 요망", "기타"}
FIELDS = ["package", "id", "file", "label", "label2", "label3", "memo", "boxes", "crop", "labeler", "source"]


def load_items(pkg):
    s = open(os.path.join(ROOT, pkg, "items.js"), encoding="utf-8").read()
    items = json.loads(re.search(r"const ITEMS = (\[.*?\]);", s, re.S).group(1))
    return {int(it["id"]): it["file"] for it in items}


def canon(j):
    """JSON 문자열을 비교용 정규형으로 (파싱 실패는 None). 숫자는 전부 float 로 맞춘다(도구는 0.0 을 0 으로 내보낸다)."""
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
                prefill[int(r["id"])] = {"boxes": canon(r["boxes"]), "crop": canon(r["crop"]),
                                         "labels": (r["label"], r["label2"], r["label3"]), "memo": r["memo"].strip()}
        assert sorted(i for _, lo, hi in sources for i in range(lo, hi + 1)) == sorted(items), "범위 합이 패키지와 다르다"

        rows, src_of, dup, mismatch, json_err, bad_label, unlabeled = {}, {}, [], [], [], [], []
        for src, lo, hi in sources:
            n_file = 0
            with open(os.path.join(SRC_DIR, src), encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    n_file += 1
                    iid = int(r["id"])
                    fname = (r.get("file") or "").strip()
                    row = {k: (r.get(k) or "").strip() for k in ("label", "label2", "label3", "memo", "boxes", "crop", "labeler")}
                    if not lo <= iid <= hi:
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
        human_memo = []
        for iid, r in rows.items():
            pf_memo = prefill.get(iid, {}).get("memo", "")
            if pf_memo and r["memo"].startswith(pf_memo):      # 프리필이 넣은 모델 메모는 떼고 사람 글만 남긴다
                r["memo"] = r["memo"][len(pf_memo):].strip()
            if r["memo"]:
                human_memo.append((iid, r["memo"]))
            if r["label2"] and r["label2"] == r["label"]:
                r["label2"] = ""
                rule["label2==label 비움"] += 1
            if r["label"] == "정상" and r["label2"] in DEFECTS:
                r["label"], r["label2"] = r["label2"], ""
                rule["정상+결함 승격"] += 1
            if r["label3"] and r["label3"] in (r["label"], r["label2"]):
                r["label3"] = ""
                rule["label3 중복 비움"] += 1

        untouched = [iid for iid, r in rows.items() if r["labeler"].startswith("모델")]
        box_mod = crop_mod = with_pf = lab_same = set_same = 0
        moved = Counter()
        for iid, r in rows.items():
            if iid not in prefill:
                continue
            pf = prefill[iid]
            with_pf += 1
            box_mod += canon(r["boxes"]) != pf["boxes"]
            crop_mod += canon(r["crop"]) != pf["crop"]
            if r["label"] == pf["labels"][0]:
                lab_same += 1
            else:
                moved[(pf["labels"][0], r["label"])] += 1
            set_same += {x for x in (r["label"], r["label2"], r["label3"]) if x} == {x for x in pf["labels"] if x}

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
        print("  labeler 분포 %s · 손대지 않은 행(모델 제안 수용) %d · 정리 규칙 적용 %s" % (
            dict(by_labeler), len(untouched), dict(rule) or "없음"))
        print("  프리필 대조 %d행: 박스 수정 %d(%.1f%%) · 자르기 수정 %d(%.1f%%)" % (
            with_pf, box_mod, 100.0 * box_mod / with_pf, crop_mod, 100.0 * crop_mod / with_pf))
        print("  라벨 일치: 주 라벨 %d/%d(%.1f%%) · 주+보조 집합 %d/%d(%.1f%%)" % (
            lab_same, with_pf, 100.0 * lab_same / with_pf, set_same, with_pf, 100.0 * set_same / with_pf))
        print("  주 라벨이 바뀐 곳(모델 제안 → 최종):", {"%s→%s" % k: v for k, v in moved.most_common()})
        print("  주 라벨 분포:", dict(dist.most_common()))
        print("  보조(label2+label3) 분포:", dict(aux.most_common()) or "없음")
        print("  사람이 적은 메모 %d건: %s" % (len(human_memo), human_memo[:20]))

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

    out = os.path.join(ROOT, "labels_final_1111_%d.csv" % len(merged))
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(merged)
    print("합본 %d행 → %s" % (len(merged), out))


if __name__ == "__main__":
    main()
