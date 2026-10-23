# -*- coding: utf-8 -*-
"""3차 수집(10-20) 라벨 병합 — 전수 재확인판 (10-21 저녁).

팀이 전체 라벨을 한 번 더 확인하고 패키지당 1개의 전수 스냅샷("labels_머지_*.csv")을
내보냈다. 1차 병합(팀원 6개 CSV 를 작업 범위로 나눠 합치던 판)은 git 이력(c2ba8e7)에 있고,
그 산출물은 csv\\merged_labels_pass1.csv 로 백업돼 있다.

- 스냅샷 4개를 그대로 채택한다(행 가공 없음 · 퇴화 박스만 제거).
- (id, file) 대조로 패키지를 검증한다 — 파일이 뒤바뀌면 여기서 걸린다.
- 1차 병합본과 diff 를 떠서 재확인에서 무엇이 바뀌었는지 report 에 남긴다.
- 산출: C:\\data\\field_20261020\\merged_labels.csv + merge_report.md
"""
import csv
import json
import os
import re
from collections import Counter

ROOT = r"C:\data\field_20261020"
DOWNLOADS = r"C:\Users\김대호\Downloads"
PREV = os.path.join(ROOT, "csv", "merged_labels_pass1.csv")   # diff 기준(1차 병합 백업)
SOURCES = [
    ("labels_머지_1-843.csv", "labeling_iphone13pro_sungwoo_1020"),
    ("labels_머지_1-330.csv", "labeling_galaxy_s25_gs_1020"),
    ("labels_머지_1-225.csv", "labeling_iphone13pro_sungwoo_boryu_1020"),
    ("labels_머지_1-195.csv", "labeling_galaxy_s25_gs_boryu_1020"),
]
PACKAGES = [p for _, p in SOURCES]
MODEL_TAG = "모델("

# 패키지별 id → file 지도
pkg_items = {}
for p in PACKAGES:
    with open(os.path.join(ROOT, p, "items.js"), encoding="utf-8") as f:
        m = re.search(r"const ITEMS = (\[.*?\]);", f.read(), re.S)
    pkg_items[p] = {it["id"]: it["file"] for it in json.loads(m.group(1))}

merged = {}
unmatched, dropped_boxes = [], 0
for src, pkg in SOURCES:
    with open(os.path.join(DOWNLOADS, src), encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            iid = int(row["id"])
            if pkg_items[pkg].get(iid) != row["file"]:
                unmatched.append((src, iid, row["file"]))
                continue
            boxes = json.loads(row["boxes"]) if row.get("boxes") else []
            good = [b for b in boxes if b[2] > 0 and b[3] > 0]
            dropped_boxes += len(boxes) - len(good)
            crop = json.loads(row["crop"]) if row.get("crop") else None
            if crop and (crop[2] <= 0 or crop[3] <= 0):
                crop = None
            merged[(pkg, iid)] = {
                "package": pkg, "id": iid, "file": row["file"], "label": row.get("label", ""),
                "label2": row.get("label2", ""), "memo": row.get("memo", ""),
                "boxes": json.dumps(good, ensure_ascii=False),
                "crop": json.dumps(crop, ensure_ascii=False) if crop else "",
                "labeler": row.get("labeler", ""), "source": src}

# ── 지시 반영 (10-21) ──
# 드라이브 중복 업로드(파일명 "(1)" 꼴, SHA256 동일) 5쌍 중 라벨러가 못 잡은 1쌍 처리:
# #487/#488 둘 다 정상이었음 → 원본명 IMG_5353.JPG(#488) 유지, 사본 #487 삭제.
# 나머지 4쌍(#54/55 · #130/131 · #142/143 · 갤럭시보류 #28/29)은 라벨러가 이미 한쪽을 삭제함.
# 10-22 추가: 부품 전체 컷을 박수진은 삭제, 다른 라벨러는 유지(#518·#574 등) — 라벨러 간
# 불일치를 "포함(정상)"으로 통일(사용자 확인 10-22: 셋 다 정상, 포함하면 부품당 5장 성립).
OVERRIDES = {
    ("labeling_iphone13pro_sungwoo_1020", 487): (
        "삭제 요망", "드라이브 중복 업로드 — IMG_5353.JPG(#488)와 SHA256 동일, #488 유지 (10-21 지시)"),
    ("labeling_iphone13pro_sungwoo_1020", 618): (
        "정상", "부품 전체 컷 — 라벨러 간 불일치를 포함으로 통일 (10-22 사용자: 정상)"),
    ("labeling_iphone13pro_sungwoo_1020", 674): (
        "정상", "부품 전체 컷 — 라벨러 간 불일치를 포함으로 통일 (10-22 사용자: 정상)"),
    ("labeling_iphone13pro_sungwoo_1020", 781): (
        "정상", "부품 전체 컷 — 라벨러 간 불일치를 포함으로 통일 (10-22 사용자: 정상)"),
    # 빈 라벨 1건 — 사용자가 현장에서 직접 확인(10-22): 편용접 확정
    ("labeling_galaxy_s25_gs_1020", 6): (
        "편용접", "현장 확인으로 확정 (10-22 사용자)"),
}
for key, (lab_v, note) in OVERRIDES.items():
    if key in merged:
        m = merged[key]
        m["label"], m["label2"] = lab_v, ""
        m["memo"] = note + ((" | " + m["memo"]) if m["memo"] else "")
        m["source"] += "|지시반영(10-21)"


# ── 복수 라벨 주/보조 정렬 (10-22) ──
# 공존 결함의 주 라벨 = **더 희귀한 클래스** (10-22 사용자 확정 — 주 라벨은 단일 라벨
# 학습의 귀속 클래스이므로 희귀 클래스의 학습 신호를 지킨다. 심각도 정보는 보조 라벨이
# 보존). 상위 3개끼리는 공존 사례가 없어 순서 영향 없음(동률은 심각도로).
# 3중 결함은 도구 슬롯이 2개라 메모란에 셋째 클래스를 남긴다(#425 사례).
PRIORITY = ["용락", "편용접", "작업 누락", "과볼록", "크레이터 크랙", "기공", "정상"]
_rank = {c: i for i, c in enumerate(PRIORITY)}
swapped = []
for r in merged.values():
    if r["label2"] and (r["label2"] == r["label"] or r["label"] == "삭제 요망"):
        r["label2"] = ""        # 무의미한 보조 라벨(주와 동일 · 삭제 행의 보조) 정리
        r["source"] += "|보조정리(10-22)"
        continue
    if r["label2"] and r["label"] in _rank and r["label2"] in _rank \
            and _rank[r["label2"]] < _rank[r["label"]]:
        r["label"], r["label2"] = r["label2"], r["label"]
        r["source"] += "|주보조정렬(10-22)"
        swapped.append((r["package"], r["id"]))

# 3중 결함 정리 (10-22 사용자): #425 = 과볼록(주) / 크레이터 크랙(보조) / 기공(메모)
_k = ("labeling_iphone13pro_sungwoo_1020", 425)
if _k in merged:
    merged[_k]["label"], merged[_k]["label2"] = "과볼록", "크레이터 크랙"
    merged[_k]["memo"] = "3중 결함 — 셋째: 기공 (10-22 사용자 정렬 · 원 메모 '크크')"
    merged[_k]["source"] += "|지시반영(10-22)"

# 크랙 전수 재검토 (10-23 김광수, crack_review_1023) — 용락 오분류 교정.
# 값은 (최종 label, 최종 label2). 주보조정렬(10-22) "이후" 상태 기준이므로 반드시 정렬 뒤에 적용한다
# (정렬 전 적용하면 원시 라벨 순서에 덮여 보조가 어긋난다 — 10-23 실측).
OVERRIDES_1023 = {
    ("labeling_galaxy_s25_gs_1020", 1): ("용락", "기공"),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1020", 112): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1020", 141): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1020", 160): ("용락", "기공"),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1020", 172): ("용락", "기공"),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1020", 200): ("용락", "기공"),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1020", 245): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_1020", 274): ("용락", "기공"),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_boryu_1020", 20): ("용락", "기공"),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_boryu_1020", 28): ("용락", "과볼록"),  # 과볼록(주)+크랙(보조)→용락 승격 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_boryu_1020", 65): ("용락", "과볼록"),  # 과볼록(주)+크랙(보조)→용락 승격 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_galaxy_s25_gs_boryu_1020", 126): ("용락", "과볼록"),  # 과볼록(주)+크랙(보조)→용락 승격 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_iphone13pro_sungwoo_1020", 89): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_iphone13pro_sungwoo_1020", 191): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_iphone13pro_sungwoo_1020", 391): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_iphone13pro_sungwoo_1020", 490): ("용락", "과볼록"),  # 과볼록(주)+크랙(보조)→용락 승격 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_iphone13pro_sungwoo_1020", 729): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_iphone13pro_sungwoo_1020", 790): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
    ("labeling_iphone13pro_sungwoo_boryu_1020", 62): ("용락", ""),  # 크랙→용락 — 공개본 기준 최종값 (재검토 10-23 김광수)
}
for key, (fl, fl2) in OVERRIDES_1023.items():
    if key not in merged:
        raise SystemExit("OVERRIDES_1023 대상 없음: %s" % (key,))
    merged[key]["label"], merged[key]["label2"] = fl, fl2
    merged[key]["memo"] = ("크랙 재검토 교정(10-23)" + ((" | " + merged[key]["memo"]) if merged[key].get("memo") else ""))

# ── 후속 추가 (10-22) ──
# IMG_4938: 폰에서 삭제됐던 main-13 의 5번째 컷 원본을 성우에게 받아 추가(id 844 —
# 패키지 id 를 밀지 않으려고 뒤에 붙임). 라벨 정상(사용자), 박스는 s480_seed7 2안 중
# A(conf 0.739)를 사용자 선택(10-22), 크롭은 A 기준 파생. items.js·large/thumbs 0844 생성됨.
EXTRA_ROWS = [{
    "package": "labeling_iphone13pro_sungwoo_1020", "id": 844, "file": "IMG_4938.JPG",
    "label": "정상", "label2": "", "memo": "후속 추가(10-22) — 결번 복구, 박스 A안 사용자 승인",
    "boxes": "[[0.3, 0.4284, 0.4555, 0.1066]]", "crop": "[0.2892, 0.2039, 0.4771, 0.4771]",
    "labeler": "김대호", "source": "후속추가(10-22)"}]
for rec in EXTRA_ROWS:
    merged[(rec["package"], rec["id"])] = rec

missing = {p: [i for i in pkg_items[p] if (p, i) not in merged] for p in PACKAGES}
model_rows = [r for r in merged.values() if r["labeler"].startswith(MODEL_TAG)]
empty_label = [r for r in merged.values() if not r["label"]]

# ── 1차 병합본과 diff ──
label_changes, other_changes = [], 0
if os.path.isfile(PREV):
    prev = {(r["package"], int(r["id"])): r
            for r in csv.DictReader(open(PREV, encoding="utf-8-sig"))}
    for key, now in merged.items():
        old = prev.get(key)
        if old is None:
            continue
        if (old["label"], old["label2"]) != (now["label"], now["label2"]):
            label_changes.append((key, old, now))
        elif (old["boxes"], old["crop"], old["memo"]) != (now["boxes"], now["crop"], now["memo"]):
            other_changes += 1

# ── 출력 ──
rows = sorted(merged.values(), key=lambda r: (r["package"], r["id"]))
out_csv = os.path.join(ROOT, "merged_labels.csv")
with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["package", "id", "file", "label", "label2", "memo",
                                      "boxes", "crop", "labeler", "source"])
    w.writeheader()
    w.writerows(rows)

rep = ["# 3차 수집(10-20) 라벨 병합 — 전수 재확인판 (2026-10-21 저녁)", "",
       "원본: " + ", ".join(s for s, _ in SOURCES) + " (패키지당 전수 스냅샷 1개)", "",
       "1차 병합본(csv/merged_labels_pass1.csv) 대비 diff 를 아래에 남긴다.", "",
       "## 패키지별 현황", "",
       "| 패키지 | 전체 | 행 수 | 누락 | 박스 수 | 자르기 수 |", "|---|---|---|---|---|---|"]
for p in PACKAGES:
    got = [r for r in rows if r["package"] == p]
    nbox = sum(len(json.loads(r["boxes"])) for r in got)
    ncrop = sum(1 for r in got if r["crop"])
    rep.append("| %s | %d | %d | %d | %d | %d |" % (p, len(pkg_items[p]), len(got), len(missing[p]), nbox, ncrop))
rep += ["", "## 라벨 분포", ""]
for p in PACKAGES:
    got = [r for r in rows if r["package"] == p]
    cnt = Counter(r["label"] for r in got if r["label"])
    cnt2 = Counter(r["label2"] for r in got if r["label2"])
    rep.append("- **%s**: " % p + ", ".join("%s %d" % kv for kv in cnt.most_common()) +
               ((" / 추가결함: " + ", ".join("%s %d" % kv for kv in cnt2.most_common())) if cnt2 else ""))
rep += ["", "## 1차 병합본 대비 라벨 변경 — %d건" % len(label_changes), ""]
for (pkg, iid), old, now in sorted(label_changes):
    rep.append("- %s #%d (%s): [%s/%s] → **[%s/%s]** (검수 %s)" % (
        pkg, iid, now["file"], old["label"] or "빈 라벨", old["label2"],
        now["label"] or "빈 라벨", now["label2"], now["labeler"]))
rep += ["", "## 기타", "",
        "- 라벨 외(박스·크롭·메모)만 바뀐 행: %d건" % other_changes,
        "- 빈 라벨: %s" % (", ".join("%s #%d" % (r["package"], r["id"]) for r in empty_label) or "없음"),
        "- labeler 가 모델로 남은 행(미검수): %d건" % len(model_rows),
        "- 퇴화 박스(폭·높이 0) 제거: %d개" % dropped_boxes,
        "- (id,file) 대조 실패 행: %d건" % len(unmatched)]
for u in unmatched[:20]:
    rep.append("  - %s id=%s %s" % u)

with open(os.path.join(ROOT, "merge_report.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(rep))
print("rows:", len(rows), "| 라벨 변경:", len(label_changes), "| 그 외 변경:", other_changes,
      "| 빈 라벨:", len(empty_label), "| 모델 행:", len(model_rows),
      "| 누락:", sum(len(v) for v in missing.values()), "| 대조실패:", len(unmatched))
print("산출:", out_csv)
