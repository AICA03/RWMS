# -*- coding: utf-8 -*-
"""4차 수집(10/22) 라벨 병합 — 팀원 CSV 5개 → merged_labels.csv (2026-10-23).

SOURCES 가 분담 확정 기록이다: 아이폰 1~800 김광수 · 801~1180 김대호 ·
갤럭시 1~300 김다혜 · 301~596 김소민 · 폐기장 전체 김대호.
(김광수 파일명의 "광수"는 패키지 별칭 혼동 — 내용은 아이폰. file 열로 실측 확인 10-23)

하는 일:
- 각 CSV에서 담당 범위의 사람 행만 취한다 (labeler가 모델인 행 = 미검수 프리필 → 버림.
  모든 id가 사람 범위로 덮이므로 무라벨 자동 채움은 쓸 일이 없어야 정상)
- 검증: 범위 밖 사람 행 · 빈 라벨 · 파일명 불일치 · 라벨 있는데 박스 0
- 프리필(labels_model_s480_e30_seed7.csv) 대비 수용률: 박스·자르기 무수정 비율 (기기 비교용)

산출: C:\data\field_20261022\merged_labels.csv + merge_report_1022.md
"""
import csv
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261022"

SOURCES = [
    # (csv 파일, 패키지 폴더, 담당자(정규화), id 범위)
    ("labels_김광수_광수_1~800.csv",   "labeling_iphone13_dh_1022",    "김광수", (1, 800)),
    ("labels_김대호_대호_801~1180.csv", "labeling_iphone13_dh_1022",    "김대호", (801, 1180)),
    ("labels_김다혜_광수_1~300.csv",   "labeling_galaxy_s25_gs_1022",  "김다혜", (1, 300)),
    ("labels_김소민_광수_301~596.csv", "labeling_galaxy_s25_gs_1022",  "김소민", (301, 596)),
    ("labels_김대호_폐기장.csv",       "labeling_pegijang_1022",       "김대호", (1, 24)),
]
# 도구 이름 칸에 들어간 변형 표기 → 정규 이름
NORMALIZE = {"김대호_폐기장": "김대호"}
# 라벨 교정 (10-23 사용자 검수): 그룹핑 중 발견된 오라벨
OVERRIDES = {
    ("labeling_galaxy_s25_gs_1022", 259): {"label": "라벨"},   # 과볼록→라벨(기록 컷) — 63+64 병합 시 5장 성립
    ("labeling_galaxy_s25_gs_1022", 396): {"label2": ""},   # 보조 크랙 삭제, 주 기공만 유지 (재검토 미판정분 사용자 지시 10-23)
    ("labeling_iphone13_dh_1022", 168): {"label": "삭제 요망"},  # g32 중복 쌍(168·169) — 169가 비드 정면이라 유지 (이미지 비교 10-23)
    ("labeling_iphone13_dh_1022", 188): {"label": "삭제 요망"},  # g35 6장 → 5장 (사용자 지시 10-23)
    ("labeling_iphone13_dh_1022", 146): {"label": "삭제 요망"},  # g30a 잔여 1장 — 귀속 불가, 폐기 (사용자 지시 10-23)
    ("labeling_galaxy_s25_gs_1022", 138): {"label": "용락", "label2": "과볼록"},  # 과볼록(주)+크랙(보조)→용락 주 승격, 과볼록 보조 강등 — 희귀 우선 규칙 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 161): {"label": "용락", "label2": "과볼록"},  # 과볼록(주)+크랙(보조)→용락 주 승격, 과볼록 보조 강등 — 희귀 우선 규칙 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 210): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 338): {"label": "용락", "label2": "기공"},  # 기공(주)+크랙(보조)→용락 주 승격, 기공 보조 강등 — 희귀 우선 규칙 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 379): {"label": "용락", "label2": "기공"},  # 기공(주)+크랙(보조)→용락 주 승격, 기공 보조 강등 — 희귀 우선 규칙 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 434): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 443): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 453): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 473): {"label": "용락", "label2": "과볼록"},  # 과볼록(주)+크랙(보조)→용락 주 승격, 과볼록 보조 강등 — 희귀 우선 규칙 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 541): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 548): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1022", 595): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_iphone13_dh_1022", 153): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_iphone13_dh_1022", 208): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_iphone13_dh_1022", 343): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_iphone13_dh_1022", 446): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_iphone13_dh_1022", 625): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_iphone13_dh_1022", 703): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
    ("labeling_iphone13_dh_1022", 880): {"label": "용락"},  # 크랙→용락 (재검토 10-23 김광수)
}
MODEL_RE = re.compile(r"^모델\(")


def load_items(pkg):
    txt = open(os.path.join(ROOT, pkg, "items.js"), encoding="utf-8").read()
    items = json.loads(re.search(r"ITEMS\s*=\s*(\[.*?\]);", txt, re.S).group(1))
    return {it["id"]: it["file"] for it in items}


def load_prefill(pkg):
    path = os.path.join(ROOT, pkg, "labels_model_s480_e30_seed7.csv")
    out = {}
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        out[int(r["id"])] = (r["boxes"], r["crop"])
    return out


items = {p: load_items(p) for _, p, _, _ in SOURCES}
prefill = {p: load_prefill(p) for _, p, _, _ in SOURCES}

merged = {}          # (pkg, id) -> row
problems = []
stats = {}

for fname, pkg, who, (lo, hi) in SOURCES:
    rows = list(csv.DictReader(open(os.path.join(ROOT, "csv", fname), encoding="utf-8-sig")))
    taken = 0
    for r in rows:
        i = int(r["id"])
        labeler = NORMALIZE.get(r["labeler"], r["labeler"])
        if MODEL_RE.match(labeler):
            continue                          # 미검수 프리필 행
        if not (lo <= i <= hi):
            problems.append(f"{fname}: 범위 밖 사람 행 id {i} (labeler {labeler}) — 버림")
            continue
        if items[pkg].get(i) != r["file"]:
            problems.append(f"{fname}: id {i} 파일명 불일치 {r['file']} ≠ {items[pkg].get(i)}")
            continue
        if not r["label"].strip():
            problems.append(f"{fname}: id {i} 사람 행인데 라벨 비어 있음")
        key = (pkg, i)
        if key in merged:
            problems.append(f"{fname}: id {i} 중복 — 이미 {merged[key]['labeler']} 행 존재")
            continue
        merged[key] = {"package": pkg, "id": i, "file": r["file"], "label": r["label"],
                       "label2": r["label2"], "memo": r["memo"], "boxes": r["boxes"],
                       "crop": r["crop"], "labeler": labeler, "source": fname}
        merged[key].update(OVERRIDES.get(key, {}))
        taken += 1
    stats[fname] = taken

# 빠진 id (전 범위가 사람으로 덮여야 정상)
missing = []
for _, pkg, _, _ in SOURCES:
    for i in items[pkg]:
        if (pkg, i) not in merged:
            missing.append((pkg, i, items[pkg][i]))
missing = sorted(set(missing))

# ---- 수용률: 프리필 대비 박스·자르기 무수정 비율 ----
def norm(s):
    try:
        return json.dumps(json.loads(s)) if s.strip() else ""
    except Exception:
        return s.strip()

acc = {}   # pkg -> dict
for (pkg, i), row in merged.items():
    a = acc.setdefault(pkg, {"n": 0, "box_same": 0, "box_diff": 0, "no_prefill": 0, "crop_same": 0})
    a["n"] += 1
    pf = prefill[pkg].get(i)
    if pf is None:
        a["no_prefill"] += 1
        continue
    if norm(row["boxes"]) == norm(pf[0]):
        a["box_same"] += 1
    else:
        a["box_diff"] += 1
    if norm(row["crop"]) == norm(pf[1]):
        a["crop_same"] += 1

# ---- 라벨 분포 ----
from collections import Counter
dist = {}
for (pkg, _), row in merged.items():
    dist.setdefault(pkg, Counter())[row["label"]] += 1

# ---- 출력 ----
out_rows = [merged[k] for k in sorted(merged, key=lambda k: (k[0], k[1]))]
with open(os.path.join(ROOT, "merged_labels.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["package", "id", "file", "label", "label2", "memo",
                                      "boxes", "crop", "labeler", "source"])
    w.writeheader()
    w.writerows(out_rows)

rep = [f"# 4차 라벨 병합 보고 (2026-10-23)", ""]
rep.append(f"병합 {len(out_rows)}행 / 전체 {sum(len(v) for v in items.values())}장 / 빠짐 {len(missing)}")
for fname, n in stats.items():
    rep.append(f"- {fname}: {n}행 채택")
rep.append("")
rep.append("## 수용률 (프리필 박스 무수정 비율)")
for pkg, a in acc.items():
    has = a["box_same"] + a["box_diff"]
    rep.append(f"- {pkg}: 박스 수용 {a['box_same']}/{has} ({100*a['box_same']/max(has,1):.1f}%) · "
               f"자르기 수용 {a['crop_same']}/{has} ({100*a['crop_same']/max(has,1):.1f}%) · 프리필 없음 {a['no_prefill']}")
rep.append("")
rep.append("## 라벨 분포 (주 라벨)")
for pkg, c in dist.items():
    rep.append(f"- {pkg}: " + " · ".join(f"{k} {v}" for k, v in c.most_common()))
rep.append("")
rep.append(f"## 문제 {len(problems)}건")
rep += [f"- {p}" for p in problems[:50]]
if missing:
    rep.append("")
    rep.append("## 빠진 id")
    rep += [f"- {p} #{i} {f}" for p, i, f in missing[:50]]
open(os.path.join(ROOT, "merge_report_1022.md"), "w", encoding="utf-8").write("\n".join(rep) + "\n")
print("\n".join(rep))
