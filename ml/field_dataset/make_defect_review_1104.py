# -*- coding: utf-8 -*-
"""결함 전수조사 패키지 생성 — 2~8차 통합 (11-04 팀장 지시).

지금까지 라벨된 전 차수(2~8차)의 확정 라벨(merged_labels / labels_final)에서 결함
클래스(편용접·작업 누락·과볼록·크레이터 크랙·용락·기공)가 주 또는 보조 라벨인 사진을
전부 모아, 표준 라벨링 도구(label.html) 형식의 검수 패키지를 만든다. 팀은 label.html
에서 labels_current_2to8.csv 를 불러와 현재 라벨을 보며 정정하고, CSV 내보내기로
돌려준다. 정정 복귀는 review_map.csv(id → 차수·패키지·원본 id)로 각 차수 라벨에 반영.

- 이미지: 각 차수 라벨링 패키지의 large/·thumbs/ 를 새 연번 id 로 복사(EXIF 회전 구움
  상태 — 박스·자르기 좌표계 일치, 원본 재처리 없음)
- file 필드: "{태그}_{원본파일명}" (태그 = 기기+차수, 예: dh7_IMG_1186.JPG) — 출처 식별용
- label.html 은 8차 배포본(v3.2)을 그대로 복사 — 자르기 자동 제안이 현행 곱하기 규칙.
  더하기 50px 새 규칙(d4de2fb)은 9차 패키지부터라 의도적으로 구판 사용(크롭 체계 혼합 방지)
- 정렬: 클래스 희귀 순(편용접→작업 누락→과볼록→크레이터 크랙→용락→기공) → 차수 → 패키지 → id

산출: C:\\data\\defect_review_1104\\ + .zip
"""
import csv
import json
import os
import re
import shutil
import sys
import zipfile
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")

DATA = r"C:\data"
OUT = os.path.join(DATA, "defect_review_1104")
SHEET = "defect_review_1104"
TEMPLATE_HTML = os.path.join(DATA, "field_20261103", "labeling_iphone13_dh_1103", "label.html")

DEFECTS = ["편용접", "작업 누락", "과볼록", "크레이터 크랙", "용락", "기공"]  # 희귀 → 흔함
RARITY = {c: i for i, c in enumerate(DEFECTS)}

# (차수, 데이터 폴더, 라벨 CSV, {패키지 폴더: 태그})
COLLECTIONS = [
    ("2차", "field_20261015", "merged_labels.csv", {
        "labeling_dslr_dahye": "dslr2", "labeling_iphone13_somin": "sm2",
        "labeling_iphone13pro_sungwoo": "sw2"}),
    ("3차", "field_20261020", "merged_labels.csv", {
        "labeling_galaxy_s25_gs_1020": "gx3", "labeling_galaxy_s25_gs_boryu_1020": "gx3b",
        "labeling_iphone13pro_sungwoo_1020": "sw3", "labeling_iphone13pro_sungwoo_boryu_1020": "sw3b"}),
    ("4차", "field_20261022", "merged_labels.csv", {
        "labeling_iphone13_dh_1022": "dh4", "labeling_galaxy_s25_gs_1022": "gx4",
        "labeling_pegijang_1022": "pg4"}),
    ("5차", "field_20261027", "merged_labels.csv", {
        "labeling_iphone13_dh_1027": "dh5", "labeling_galaxy25_gs_1027": "gx5",
        "labeling_폐기장_1027": "pg5"}),
    ("6차", "field_20261029", "merged_labels.csv", {
        "labeling_iphone13_dh_1029": "dh6", "labeling_galaxy25_gs_1029v2": "gx6",
        "labeling_폐기장_1029": "pg6"}),
    ("7차", "field_20261102", "labels_final_1102_2121.csv", {
        "labeling_iphone13_dh_1102": "dh7", "labeling_iphone13pro_sw_1102": "sw7"}),
    ("8차", "field_20261103", "labels_final_1103_1107.csv", {
        "labeling_iphone13_dh_1103": "dh8", "labeling_iphone13pro_sw_1103": "sw8",
        "labeling_폐기장_1103": "pg8"}),
]


def load_items(pkg_dir):
    txt = open(os.path.join(pkg_dir, "items.js"), encoding="utf-8").read()
    m = re.search(r"const ITEMS = (\[.*?\]);", txt, re.S)
    return {it["id"]: it for it in json.loads(m.group(1))}


picked = []          # (정렬키, 차수, 루트, 패키지, 태그, 행, 원본 item)
skipped_labels = Counter()
errors = []
for coll_i, (coll, folder, label_csv, pkgs) in enumerate(COLLECTIONS):
    root = os.path.join(DATA, folder)
    items_cache = {}
    with open(os.path.join(root, label_csv), encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        labs = [r.get(k, "") for k in ("label", "label2", "label3")]
        defect_labs = [x for x in labs if x in DEFECTS]
        if not defect_labs:
            if labs[0] and labs[0] not in ("정상", "라벨", "삭제 요망", "비드가 아닌 것"):
                skipped_labels[labs[0]] += 1  # 오버랩·기타 등 비결함 특이 라벨 집계
            continue
        pkg = r["package"]
        if pkg not in pkgs:
            errors.append("%s: 매핑에 없는 패키지 %s (id %s)" % (coll, pkg, r["id"]))
            continue
        if pkg not in items_cache:
            items_cache[pkg] = load_items(os.path.join(root, pkg))
        it = items_cache[pkg].get(int(r["id"]))
        if it is None or it["file"] != r["file"]:
            errors.append("%s %s id %s: items.js 와 파일명 불일치(%s vs %s)" % (
                coll, pkg, r["id"], r["file"], it and it["file"]))
            continue
        key = (RARITY[defect_labs[0] if r["label"] not in DEFECTS else r["label"]],
               coll_i, pkg, int(r["id"]))
        picked.append((key, coll, root, pkg, pkgs[pkg], r, it))

if errors:
    print("!! 생성 중단 — 선행 불일치 %d건:" % len(errors))
    for e in errors[:20]:
        print("  ", e)
    sys.exit(1)

picked.sort(key=lambda x: x[0])
print("대상 %d장 (비결함 특이 라벨 제외: %s)" % (len(picked), dict(skipped_labels) or "없음"))

# ── 패키지 조립 ──
for sub in ("large", "thumbs"):
    os.makedirs(os.path.join(OUT, sub), exist_ok=True)
shutil.copy2(TEMPLATE_HTML, os.path.join(OUT, "label.html"))

new_items = []
cur_rows = []
map_rows = []
aux_only = 0
for new_id, (_, coll, root, pkg, tag, r, it) in enumerate(picked, 1):
    src = "%04d.jpg" % int(r["id"])
    dst = "%04d.jpg" % new_id
    for sub in ("large", "thumbs"):
        shutil.copy2(os.path.join(root, pkg, sub, src), os.path.join(OUT, sub, dst))
    disp = "%s_%s" % (tag, r["file"])
    new_items.append({"id": new_id, "file": disp, "w": it["w"], "h": it["h"]})
    cur_rows.append({"id": new_id, "file": disp, "label": r["label"],
                     "label2": r.get("label2", ""), "label3": r.get("label3", ""),
                     "memo": r.get("memo", ""), "boxes": r["boxes"], "crop": r["crop"],
                     "labeler": r.get("labeler", "")})
    map_rows.append({"id": new_id, "file": disp, "round": coll, "package": pkg,
                     "src_id": r["id"], "src_file": r["file"], "label": r["label"],
                     "label2": r.get("label2", ""), "label3": r.get("label3", "")})
    if r["label"] not in DEFECTS:
        aux_only += 1

with open(os.path.join(OUT, "items.js"), "w", encoding="utf-8") as f:
    f.write('const SHEET = "%s";\nconst ITEMS = %s;\n' % (
        SHEET, json.dumps(new_items, ensure_ascii=False)))

for name, rows, cols in [
        ("labels_current_2to8.csv", cur_rows,
         ["id", "file", "label", "label2", "label3", "memo", "boxes", "crop", "labeler"]),
        ("review_map.csv", map_rows,
         ["id", "file", "round", "package", "src_id", "src_file", "label", "label2", "label3"])]:
    with open(os.path.join(OUT, name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(rows)

# ── 집계 ──
by_class = Counter(r["label"] if r["label"] in DEFECTS else "(보조만)" for _, _, _, _, _, r, _ in picked)
by_round = Counter(coll for _, coll, _, _, _, _, _ in picked)
print("주 라벨 분포:", dict(sorted(by_class.items(), key=lambda kv: -kv[1])))
print("차수 분포:", dict(sorted(by_round.items())))
print("주 라벨 비결함(보조만 결함): %d장" % aux_only)

zp = OUT + ".zip"
if os.path.exists(zp):
    os.remove(zp)
with zipfile.ZipFile(zp, "w", zipfile.ZIP_STORED) as z:
    for dp, _, fs in os.walk(OUT):
        for fn in fs:
            p = os.path.join(dp, fn)
            z.write(p, os.path.relpath(p, os.path.dirname(OUT)))
print("zip: %.1fMB -> %s" % (os.path.getsize(zp) / 1e6, zp))
