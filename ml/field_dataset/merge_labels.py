# -*- coding: utf-8 -*-
"""팀원 라벨 CSV 병합 + 검증.

- 각 행이 어느 패키지 것인지 (id, file) 대조로 판별
- 퇴화 박스(w·h=0) 제거, 중복 id 충돌 보고(나중 파일 우선)
- 10-16 김대호 지시 반영: 박스만 있던 6건 라벨 확정, 무라벨(행 없음)은 전부 '삭제 요망'으로 채움
- 산출: merged_labels.csv (package 열 추가) + merge_report.md
"""
import csv
import json
import os
import re
from collections import Counter

ROOT = r"C:\data\field_20261015"
DOWNLOADS = r"C:\Users\김대호\Downloads"
# 10-16 16시 갱신분 반영. 김대호 파일 2개는 불러오기로 팀 작업을 합친 전체 내보내기라
# 이전 파일(김대호(2)·김소민(2)·김소민.csv)을 대체한다.
# 김소민 (3)의 281~406 구간은 전부 갱신 전 옛 내용과 동일함을 확인(10-16) → 200~280만 반영.
SOURCES = [
    "labels_신성우 (1).csv",
    "labels_박수진.csv",
    "labels_김대호_소민사진_업데이트.csv",
    "labels_김대호_성우사진_업데이트(281-406).csv",
    "labels_김소민 (3).csv",
]
ID_FILTER = {"labels_김소민 (3).csv": (200, 280)}   # 이 파일은 해당 id 범위만 읽는다
PACKAGES = ["labeling_iphone13pro_sungwoo", "labeling_dslr_dahye", "labeling_iphone13_somin"]

# 10-16 김대호 지시: 박스만 있던 행의 라벨 확정
# 10-17 추가: DSLR #64는 메모("편용접")대로 라벨을 편용접으로 확정
# 10-17 부품 그룹 검수: 같은 비드를 뒤집어 찍은 중복 쌍 — 결함이 보이는 쪽을 남기고 삭제
#   #48(↔#47 유지) · #100(↔#99 기공 유지) · #115(↔#114 기공 유지)
# 10-17 중복 부품 정리: 부품19+20과 부품47은 같은 부품을 두 번 촬영한 것(용락 구멍·스패터 자국 일치로 확인).
#   디테일이 더 좋은 부품47을 유지하고 부품19+20의 실사용 5장을 삭제.
# 크랙 전수 재검토 (10-23 김광수, crack_review_1023) — 용락 오분류 교정.
# 주=크랙이면 label만, 주=기공/과볼록(보조 크랙)이면 용락 승격 + 기존 주를 보조로 강등(희귀 우선 규칙 10-22).
OVERRIDES_1023 = {
    ("labeling_dslr_dahye", 131): {"label": "용락"},
    ("labeling_dslr_dahye", 137): {"label": "용락"},
    ("labeling_dslr_dahye", 140): {"label": "용락"},
    ("labeling_dslr_dahye", 175): {"label": "용락", "label2": "기공"},  # 기공(주)+크랙(보조) → 용락 승격, 희귀 우선
    ("labeling_dslr_dahye", 218): {"label": "용락"},
    ("labeling_dslr_dahye", 296): {"label": "용락", "label2": "기공"},  # 기공(주)+크랙(보조) → 용락 승격, 희귀 우선
    ("labeling_dslr_dahye", 332): {"label": "용락"},
    ("labeling_dslr_dahye", 374): {"label": "용락"},
    ("labeling_dslr_dahye", 420): {"label": "용락"},
    ("labeling_dslr_dahye", 488): {"label": "용락"},
    ("labeling_dslr_dahye", 520): {"label": "용락", "label2": "기공"},  # 기공(주)+크랙(보조) → 용락 승격, 희귀 우선
    ("labeling_dslr_dahye", 544): {"label": "용락"},
    ("labeling_iphone13pro_sungwoo", 22): {"label": "용락"},
    ("labeling_iphone13pro_sungwoo", 108): {"label": "용락"},
    ("labeling_iphone13pro_sungwoo", 250): {"label": "용락"},
    ("labeling_iphone13_somin", 1): {"label": "용락", "label2": "기공"},  # 기공(주)+크랙(보조) → 용락 승격, 희귀 우선
    ("labeling_iphone13_somin", 16): {"label": "용락"},
    ("labeling_iphone13_somin", 23): {"label": "용락"},
}

OVERRIDES = {
    ("labeling_iphone13pro_sungwoo", 99): "삭제 요망",
    ("labeling_iphone13pro_sungwoo", 101): "삭제 요망",
    ("labeling_iphone13pro_sungwoo", 102): "삭제 요망",
    ("labeling_iphone13pro_sungwoo", 103): "삭제 요망",
    ("labeling_iphone13pro_sungwoo", 105): "삭제 요망",
    ("labeling_iphone13pro_sungwoo", 48): "삭제 요망",
    ("labeling_iphone13pro_sungwoo", 100): "삭제 요망",
    ("labeling_iphone13pro_sungwoo", 115): "삭제 요망",
    ("labeling_dslr_dahye", 64): "편용접",
    ("labeling_iphone13pro_sungwoo", 207): "삭제 요망",
    ("labeling_dslr_dahye", 6): "삭제 요망",
    ("labeling_dslr_dahye", 22): "삭제 요망",
    ("labeling_dslr_dahye", 115): "삭제 요망",
    ("labeling_dslr_dahye", 183): "정상",
    ("labeling_dslr_dahye", 279): "정상",
}
FILL_MISSING = "삭제 요망"   # 무라벨(행 없음) = 삭제 (10-16 결정)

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

merged = {}          # (pkg, id) -> row dict
conflicts = []
dropped_boxes = 0
unmatched = []

src_paths = [os.path.join(DOWNLOADS, s) for s in SOURCES]
src_paths.sort(key=os.path.getmtime)  # 나중 파일이 우선하도록 시간순 처리

for path in src_paths:
    src = os.path.basename(path)
    lo, hi = ID_FILTER.get(src, (None, None))
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            iid = int(row["id"])
            if lo is not None and not (lo <= iid <= hi):
                continue
            pkg = find_pkg(iid, row["file"])
            if pkg is None:
                unmatched.append((src, iid, row["file"]))
                continue
            boxes = json.loads(row["boxes"]) if row.get("boxes") else []
            good = [b for b in boxes if b[2] > 0 and b[3] > 0]
            dropped_boxes += len(boxes) - len(good)
            crop = json.loads(row["crop"]) if row.get("crop") else None
            if crop and (crop[2] <= 0 or crop[3] <= 0):
                crop = None
            rec = {"package": pkg, "id": iid, "file": row["file"], "label": row.get("label", ""),
                   "label2": row.get("label2", ""), "memo": row.get("memo", ""),
                   "boxes": json.dumps(good, ensure_ascii=False), "crop": json.dumps(crop, ensure_ascii=False) if crop else "",
                   "labeler": row.get("labeler", ""), "source": src}
            key = (pkg, iid)
            if key in merged and (merged[key]["label"], merged[key]["boxes"], merged[key]["crop"]) != (rec["label"], rec["boxes"], rec["crop"]):
                conflicts.append((merged[key], rec))
            merged[key] = rec  # 나중 파일 우선

# ── 지시 반영: 라벨 확정 + 무라벨 채움 ──
for key, lab in OVERRIDES.items():
    if key in merged:
        merged[key]["label"] = lab
        merged[key]["source"] += "|지시반영(10-16)"
    else:
        pkg, iid = key
        merged[key] = {"package": pkg, "id": iid, "file": pkg_items[pkg][iid], "label": lab, "label2": "",
                       "memo": "", "boxes": "[]", "crop": "", "labeler": "", "source": "지시반영(10-16)"}

for key, flds in OVERRIDES_1023.items():
    if key in merged:
        merged[key].update(flds)
        merged[key]["memo"] = ("크랙 재검토 교정(10-23)" + ((" | " + merged[key]["memo"]) if merged[key].get("memo") else ""))
    else:
        raise SystemExit("OVERRIDES_1023 대상 없음: %s" % (key,))
# 10-17 보류: #194(부품37 고아 컷)는 팀 상의 전까지 사용 금지. 특히 시험셋에 절대 포함하지 않는다.
#   후속 파이프라인(크롭 추출·시험셋 추출)은 memo가 '보류'로 시작하는 행을 제외해야 한다.
HOLDS = {("labeling_iphone13pro_sungwoo", 194): "보류: 팀 상의 필요(버릴지·왜 찍었는지) · 시험셋 포함 금지 (10-17)"}
NOTES = {}
for iid in (99, 101, 102, 103, 105):
    NOTES[("labeling_iphone13pro_sungwoo", iid)] = "중복 부품: 부품47과 동일 부품 재촬영분 — 부품47 유지, 이쪽 삭제 (10-17)"
for iid in (242, 243, 244, 245, 246, 247, 248):
    NOTES[("labeling_iphone13pro_sungwoo", iid)] = "이 부품은 두 번 촬영됨(부품19+20은 중복으로 삭제) (10-17)"
for key, note in list(HOLDS.items()) + list(NOTES.items()):
    if key in merged:
        m = merged[key]
        m["memo"] = note + ((" | " + m["memo"]) if m["memo"] else "")

auto_filled = {p: [] for p in PACKAGES}
for p in PACKAGES:
    for iid, fname in pkg_items[p].items():
        if (p, iid) not in merged:
            merged[(p, iid)] = {"package": p, "id": iid, "file": fname, "label": FILL_MISSING, "label2": "",
                                "memo": "", "boxes": "[]", "crop": "", "labeler": "",
                                "source": "auto-무라벨(10-16 결정)"}
            auto_filled[p].append(iid)
empty_label_rows = [r for r in merged.values() if not r["label"]]

# ── 출력 ──
out_csv = os.path.join(ROOT, "merged_labels.csv")
rows = sorted(merged.values(), key=lambda r: (r["package"], r["id"]))
with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["package", "id", "file", "label", "label2", "memo", "boxes", "crop", "labeler", "source"])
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

rep = ["# 라벨 병합 결과 (2026-10-16, 지시 반영판)", "",
       "원본: " + ", ".join(SOURCES), "",
       "반영한 결정: ① 박스만 있던 6건 라벨 확정(성우 207·DSLR 6·22·115 → 삭제 요망 / DSLR 183·279 → 정상) "
       "② 무라벨(행 없음) 전부 '삭제 요망'으로 명시 채움", "",
       "✅ DSLR 자동 채움 489장은 의도된 삭제가 맞음을 김대호가 확인함 (10-16). DSLR 작업은 완료 상태다.", "",
       "## 패키지별 현황", ""]
rep.append("| 패키지 | 전체 | 유지(라벨 완료, 삭제 제외) | 삭제 요망 합계 | ㄴ그중 자동 채움 | 박스 수 | 자르기 수 |")
rep.append("|---|---|---|---|---|---|---|")
for p in PACKAGES:
    got = [r for r in rows if r["package"] == p]
    keep = [r for r in got if r["label"] and r["label"] != "삭제 요망"]
    dele = [r for r in got if r["label"] == "삭제 요망"]
    nbox = sum(len(json.loads(r["boxes"])) for r in got)
    ncrop = sum(1 for r in got if r["crop"])
    rep.append("| %s | %d | %d | %d | %d | %d | %d |" % (p, len(pkg_items[p]), len(keep), len(dele), len(auto_filled[p]), nbox, ncrop))
rep += ["", "## 라벨 분포 (삭제 요망 포함)", ""]
for p in PACKAGES:
    cnt = Counter(r["label"] for r in rows if r["package"] == p and r["label"])
    cnt2 = Counter(r["label2"] for r in rows if r["package"] == p and r["label2"])
    rep.append("- **%s**: " % p + ", ".join("%s %d" % kv for kv in cnt.most_common()) +
               ((" / 추가결함: " + ", ".join("%s %d" % kv for kv in cnt2.most_common())) if cnt2 else ""))
rep += ["", "## 자동 채움(무라벨 → 삭제 요망) id", ""]
for p in PACKAGES:
    rep.append("- **%s** (%d장): %s" % (p, len(auto_filled[p]), ranges(auto_filled[p]) if auto_filled[p] else "없음"))
rep += ["", "## 라벨 없는 행 (지시 반영 후 남은 것) — %d건" % len(empty_label_rows), ""]
for r in empty_label_rows[:40]:
    rep.append("- %s #%d %s (%s, %s)" % (r["package"], r["id"], r["file"], r["labeler"], r["source"]))
rep += ["", "## 충돌 (같은 사진에 서로 다른 내용, 나중 파일 채택) — %d건" % len(conflicts), ""]
for a, b in conflicts:
    rep.append("- %s #%d: [%s/%s/박스%d] (%s, %s) → **[%s/%s/박스%d] (%s, %s) 채택**" % (
        a["package"], a["id"], a["label"], a["label2"], len(json.loads(a["boxes"])), a["labeler"], a["source"],
        b["label"], b["label2"], len(json.loads(b["boxes"])), b["labeler"], b["source"]))
rep += ["", "## 기타", "",
        "- 퇴화 박스(폭·높이 0) 제거: %d개" % dropped_boxes,
        "- 패키지 식별 실패 행: %d건" % len(unmatched)]
for u in unmatched[:20]:
    rep.append("  - %s id=%s %s" % u)

with open(os.path.join(ROOT, "merge_report.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(rep))
print("rows:", len(rows), "| keep:", sum(1 for r in rows if r["label"] and r["label"] != "삭제 요망"),
      "| delete:", sum(1 for r in rows if r["label"] == "삭제 요망"),
      "| no-label:", len(empty_label_rows), "| conflicts:", len(conflicts))
