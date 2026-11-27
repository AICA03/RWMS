# -*- coding: utf-8 -*-
"""희귀 클래스 운용 분석 (GPU 불요, 10-28 팀장 지시로 즉시 실행).

A. 이항 미검 분해 — 희귀 결함이 "이름은 틀려도 결함으로는" 잡히는가.
   val410 preds.csv (320·800 각 시드 3) 에서 클래스별로:
   - argmax 포착: pred_class != good 인 비율 (뭐로 분류됐는지 무관)
   - 임계값 포착: defect_score >= t (t = 0.3/0.5/0.7)
   - 오분류 행선지: 잡혔지만 다른 클래스로 불린 경우 어디로 갔나

B. 동반 결함 부품 분석 — 희귀 결함 부품이 흔한 결함(기공·크랙·오버랩)을 같이 갖는가.
   part_no 가 있는 전 매니페스트(v2 val/test · v3 · v4 · v5)에서 부품 단위 집계.
"""
import collections
import csv
import glob
import os
import statistics as st

SC = os.path.dirname(os.path.abspath(__file__))
REPO = r"C:\workspace\FP-03\ml\field_dataset"
RARE = ["용락", "과볼록", "작업 누락", "편용접"]
COMMON = {"기공", "크레이터 크랙", "오버랩"}

# ───────────────────────── A. 이항 미검 분해 ─────────────────────────
print("=" * 86)
print("A. 희귀 클래스 이항 포착 — val 410 · 'pred != good 이면 포착' (클래스 명중 무관)")
print("=" * 86)
for res in ("320", "800"):
    files = sorted(glob.glob(os.path.join(SC, "preds", "v234_11n_%s_s*.csv" % res)))
    per_seed = []   # [ {label: (포착수, 전체수, t05포착, 행선지Counter)} ]
    for f in files:
        d = collections.defaultdict(lambda: [0, 0, 0, collections.Counter()])
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            gt = r["gt_label"].strip()
            if gt == "정상":
                continue
            e = d[gt]
            e[1] += 1
            caught = r["pred_class"] != "good"
            if caught:
                e[0] += 1
                e[3][r["pred_class"]] += 1
            if float(r["defect_score"]) >= 0.5:
                e[2] += 1
        per_seed.append(d)
    print("\n[%s] %d시드 평균" % (res, len(files)))
    print("%-14s %4s | %-18s %-18s | %s" % ("클래스", "n", "argmax 포착", "임계 0.5 포착", "잡혔을 때 행선지(시드 합산)"))
    order = ["크레이터 크랙", "기공"] + RARE
    for cls in order:
        if not any(cls in d for d in per_seed):
            continue
        n = per_seed[0][cls][1]
        am = [d[cls][0] for d in per_seed]
        t5 = [d[cls][2] for d in per_seed]
        dest = collections.Counter()
        for d in per_seed:
            dest.update(d[cls][3])
        print("%-14s %4d | %5.1f/%d (%4.0f%%)    %5.1f/%d (%4.0f%%)   | %s"
              % (cls, n, st.mean(am), n, 100 * st.mean(am) / n,
                 st.mean(t5), n, 100 * st.mean(t5) / n,
                 " ".join("%s %d" % kv for kv in dest.most_common(4))))

# ───────────────────────── B. 동반 결함 부품 분석 ─────────────────────────
print()
print("=" * 86)
print("B. 희귀 결함 부품의 동반 결함 — part_no 있는 전 매니페스트 (v2 val/test · v3 · v4 · v5)")
print("=" * 86)
SRC = [
    ("v2", [os.path.join(REPO, "val_manifest.csv"), os.path.join(REPO, "test_manifest.csv")]),
    ("v3", [os.path.join(REPO, "manifests_v3", s) for s in
            ("train_manifest.csv", "val_manifest.csv", "test_manifest.csv")]),
    ("v4", [os.path.join(REPO, "manifests_v4", s) for s in
            ("train_manifest.csv", "val_manifest.csv", "test_manifest.csv")]),
    ("v5", [os.path.join(REPO, "manifests_v5", s) for s in
            ("train_manifest.csv", "val_manifest.csv", "test_manifest.csv")]),
]
parts = collections.defaultdict(lambda: {"labels": collections.Counter(), "gen": ""})
skipped = 0
for gen, paths in SRC:
    for p in paths:
        if not os.path.isfile(p):
            continue
        for r in csv.DictReader(open(p, encoding="utf-8-sig")):
            pn = (r.get("part_no") or "").strip()
            if not pn:
                skipped += 1
                continue
            key = (gen, pn)
            parts[key]["gen"] = gen
            for l in (r.get("label", ""), r.get("label2", "")):
                l = l.strip()
                if l:
                    parts[key]["labels"][l] += 1
print("부품 %d개 집계 (part_no 없는 행 %d건은 v2 train — 선례상 제외)" % (len(parts), skipped))
print()
print("%-10s %8s | %-24s %-20s %s" % ("희귀 클래스", "보유 부품", "흔한 결함 동반", "다중 결함 비드", "단독(위험 노출)"))
for cls in RARE:
    hold = [k for k, v in parts.items() if v["labels"].get(cls, 0) > 0]
    if not hold:
        continue
    acc = sum(1 for k in hold if any(parts[k]["labels"].get(c, 0) > 0 for c in COMMON))
    multi = sum(1 for k in hold
                if sum(n for l, n in parts[k]["labels"].items() if l not in ("정상", "라벨", "삭제 요망", "비드가 아닌 것")) >= 2)
    alone = [k for k in hold if not any(parts[k]["labels"].get(c, 0) > 0 for c in COMMON)]
    by_gen = collections.Counter(k[0] for k in alone)
    print("%-10s %6d개 | %4d개 (%3.0f%%)           %4d개 (%3.0f%%)       %d개 %s"
          % (cls, len(hold), acc, 100 * acc / len(hold), multi, 100 * multi / len(hold),
             len(alone), dict(by_gen) if alone else ""))
print()
# 단독 부품 상세 — 어떤 것들인가
for cls in RARE:
    alone = [k for k, v in parts.items() if v["labels"].get(cls, 0) > 0
             and not any(v["labels"].get(c, 0) > 0 for c in COMMON)]
    if alone:
        print("%s 단독 부품: %s" % (cls, ", ".join("%s/%s" % k for k in sorted(alone)[:12])))
