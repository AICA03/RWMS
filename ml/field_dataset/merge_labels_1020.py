# -*- coding: utf-8 -*-
"""3차 수집(10-20) 팀원 라벨 CSV 병합 + 검증.

2차용 merge_labels.py 와 다른 점:
- 3차는 prefill_boxes 로 모든 행이 미리 채워져 있어, 내보내기 CSV 가 전체 행을 담는다.
  **검수 여부는 labeler 컬럼으로 판별한다** — 사람 이름이면 검수 완료, "모델(…)"이면 미검수.
- 아이폰 본촬영은 3명이 구간을 나눠 작업(파일명의 1-400 꼴 범위). 같은 파일을 통째로
  합치면 나중 파일의 미검수 "모델" 행이 앞사람 검수 행을 덮으므로, **사람 검수 행만 채택**한다.
- 무라벨 자동 채움("삭제 요망")은 하지 않는다 — 2차의 10-16 결정은 2차 한정. 미검수 행은
  모델 예측(또는 빈 행)을 그대로 두고 report 에 남겨 재작업 대상으로 추적한다.
- 산출: C:\\data\\field_20261020\\merged_labels.csv + merge_report.md
"""
import csv
import json
import os
import re
from collections import Counter

ROOT = r"C:\data\field_20261020"
DOWNLOADS = r"C:\Users\김대호\Downloads"
# (파일, 담당 패키지, 담당 id 범위) — 범위는 파일명의 작업 구간. 범위 밖 사람 검수 행도
# 채택하되(의도된 수정으로 간주) report 에 따로 적는다.
SOURCES = [
    ("labels_신성우_1-400.csv", "labeling_iphone13pro_sungwoo_1020", (1, 400)),
    ("labels_김광수_401-599.csv", "labeling_iphone13pro_sungwoo_1020", (401, 599)),
    ("labels_박수진_600-843.csv", "labeling_iphone13pro_sungwoo_1020", (600, 843)),
    ("labels_김광수_1-330.csv", "labeling_galaxy_s25_gs_1020", (1, 330)),
    ("labels_김다혜_1-195.csv", "labeling_galaxy_s25_gs_boryu_1020", (1, 195)),
    ("labels_김대호_1-225.csv", "labeling_iphone13pro_sungwoo_boryu_1020", (1, 225)),
]
PACKAGES = ["labeling_iphone13pro_sungwoo_1020", "labeling_galaxy_s25_gs_1020",
            "labeling_iphone13pro_sungwoo_boryu_1020", "labeling_galaxy_s25_gs_boryu_1020"]
MODEL_TAG = "모델("

# 패키지별 id → file 지도
pkg_items = {}
for p in PACKAGES:
    with open(os.path.join(ROOT, p, "items.js"), encoding="utf-8") as f:
        m = re.search(r"const ITEMS = (\[.*?\]);", f.read(), re.S)
    pkg_items[p] = {it["id"]: it["file"] for it in json.loads(m.group(1))}

def find_pkg(iid, fname):
    for p in PACKAGES:
        if pkg_items[p].get(iid) == fname:
            return p
    return None

def clean(row, pkg, src):
    boxes = json.loads(row["boxes"]) if row.get("boxes") else []
    good = [b for b in boxes if b[2] > 0 and b[3] > 0]
    crop = json.loads(row["crop"]) if row.get("crop") else None
    if crop and (crop[2] <= 0 or crop[3] <= 0):
        crop = None
    return {"package": pkg, "id": int(row["id"]), "file": row["file"],
            "label": row.get("label", ""), "label2": row.get("label2", ""),
            "memo": row.get("memo", ""), "boxes": json.dumps(good, ensure_ascii=False),
            "crop": json.dumps(crop, ensure_ascii=False) if crop else "",
            "labeler": row.get("labeler", ""), "source": src}, len(boxes) - len(good)

merged = {}            # (pkg, id) -> 사람 검수 행
model_rows = {}        # (pkg, id) -> 모델 행 (미검수 대비 보관)
conflicts, unmatched, out_of_range = [], [], []
pkg_mismatch, dropped_boxes = [], 0

for src, declared_pkg, (lo, hi) in SOURCES:
    with open(os.path.join(DOWNLOADS, src), encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            iid = int(row["id"])
            pkg = find_pkg(iid, row["file"])
            if pkg is None:
                unmatched.append((src, iid, row["file"]))
                continue
            if pkg != declared_pkg:
                pkg_mismatch.append((src, iid, row["file"], pkg))
            rec, nd = clean(row, pkg, src)
            dropped_boxes += nd
            key = (pkg, iid)
            if rec["labeler"].startswith(MODEL_TAG):
                model_rows.setdefault(key, rec)
                continue
            if not (lo <= iid <= hi):
                out_of_range.append((src, iid, rec["labeler"], rec["label"]))
            if key in merged and (merged[key]["label"], merged[key]["label2"], merged[key]["boxes"],
                                  merged[key]["crop"]) != (rec["label"], rec["label2"], rec["boxes"], rec["crop"]):
                conflicts.append((merged[key], rec))
            merged[key] = rec  # SOURCES 뒤 파일 우선

# 미검수(사람 행 없음): 모델 행이 있으면 그대로, 그것도 없으면(박스 0 + 손 안 댐) 빈 행
unreviewed = {p: [] for p in PACKAGES}
for p in PACKAGES:
    for iid, fname in pkg_items[p].items():
        key = (p, iid)
        if key in merged:
            continue
        unreviewed[p].append(iid)
        merged[key] = model_rows.get(key) or {
            "package": p, "id": iid, "file": fname, "label": "", "label2": "", "memo": "",
            "boxes": "[]", "crop": "", "labeler": "", "source": "행 없음(미검수)"}

# ── 출력 ──
rows = sorted(merged.values(), key=lambda r: (r["package"], r["id"]))
out_csv = os.path.join(ROOT, "merged_labels.csv")
with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["package", "id", "file", "label", "label2", "memo",
                                      "boxes", "crop", "labeler", "source"])
    w.writeheader()
    w.writerows(rows)

def ranges(ids):
    ids = sorted(ids)
    out, s = [], None
    for i, v in enumerate(ids):
        if s is None:
            s = v
        if i + 1 == len(ids) or ids[i + 1] != v + 1:
            out.append(str(s) if s == v else "%d~%d" % (s, v))
            s = None
    return ", ".join(out)

rep = ["# 3차 수집(10-20) 라벨 병합 결과 (2026-10-21)", "",
       "원본: " + ", ".join(s for s, _, _ in SOURCES), "",
       "규칙: 사람 검수 행(labeler≠모델)만 채택 · 미검수는 모델 예측 행 유지(라벨 비움) · "
       "무라벨 자동 채움 없음(2차의 10-16 결정은 2차 한정)", "",
       "## 패키지별 현황", "",
       "| 패키지 | 전체 | 검수 완료 | 미검수 | 박스 수 | 자르기 수 |", "|---|---|---|---|---|---|"]
for p in PACKAGES:
    got = [r for r in rows if r["package"] == p]
    human = [r for r in got if r["labeler"] and not r["labeler"].startswith(MODEL_TAG)]
    nbox = sum(len(json.loads(r["boxes"])) for r in got)
    ncrop = sum(1 for r in got if r["crop"])
    rep.append("| %s | %d | %d | %d | %d | %d |" % (p, len(got), len(human), len(unreviewed[p]), nbox, ncrop))
rep += ["", "## 라벨 분포 (검수 완료 행만)", ""]
for p in PACKAGES:
    human = [r for r in rows if r["package"] == p and r["labeler"] and not r["labeler"].startswith(MODEL_TAG)]
    cnt = Counter(r["label"] for r in human if r["label"])
    cnt2 = Counter(r["label2"] for r in human if r["label2"])
    nolabel = sum(1 for r in human if not r["label"])
    rep.append("- **%s**: " % p + ", ".join("%s %d" % kv for kv in cnt.most_common()) +
               ((" / 추가결함: " + ", ".join("%s %d" % kv for kv in cnt2.most_common())) if cnt2 else "") +
               ((" / ⚠️ 검수했는데 라벨 빈 행 %d" % nolabel) if nolabel else ""))
rep += ["", "## 미검수 id", ""]
for p in PACKAGES:
    rep.append("- **%s** (%d장): %s" % (p, len(unreviewed[p]), ranges(unreviewed[p]) if unreviewed[p] else "없음"))
rep += ["", "## 담당 범위 밖 검수 행 (채택함 — 의도 확인 필요) — %d건" % len(out_of_range), ""]
for src, iid, who, lab in out_of_range:
    rep.append("- %s: id %d (%s, 라벨 %s)" % (src, iid, who, lab or "없음"))
rep += ["", "## 충돌 (같은 사진에 서로 다른 내용, 뒤 파일 채택) — %d건" % len(conflicts), ""]
for a, b in conflicts:
    rep.append("- %s #%d: [%s/%s] (%s, %s) → **[%s/%s] (%s, %s) 채택**" % (
        a["package"], a["id"], a["label"], a["label2"], a["labeler"], a["source"],
        b["label"], b["label2"], b["labeler"], b["source"]))
rep += ["", "## 기타", "",
        "- 퇴화 박스(폭·높이 0) 제거: %d개" % dropped_boxes,
        "- 패키지 식별 실패 행: %d건" % len(unmatched),
        "- 선언 패키지와 (id,file) 대조 불일치: %d건" % len(pkg_mismatch)]
for u in unmatched[:20]:
    rep.append("  - 식별 실패: %s id=%s %s" % u)
for u in pkg_mismatch[:20]:
    rep.append("  - 대조 불일치: %s id=%s %s → %s" % u)

with open(os.path.join(ROOT, "merge_report.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(rep))
total_human = sum(1 for r in rows if r["labeler"] and not r["labeler"].startswith(MODEL_TAG))
print("rows:", len(rows), "| 검수:", total_human,
      "| 미검수:", sum(len(v) for v in unreviewed.values()),
      "| 충돌:", len(conflicts), "| 범위밖:", len(out_of_range),
      "| 식별실패:", len(unmatched), "| 대조불일치:", len(pkg_mismatch))
print("산출:", out_csv)
