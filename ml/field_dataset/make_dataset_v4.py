# -*- coding: utf-8 -*-
"""현장 데이터셋 v4 생성 — 4차 수집(10/22) 분할 (10-23 사용자 확정안).

입력 (전부 C:\data\field_20261022): merged_labels.csv · part_groups.csv · 원본 폴더 3개

분할 규칙 (10-23 확정 — "평가셋 부족분 충족 우선", v3 원칙 승계):
- 분할 풀 = 갤럭시 96그룹 + 아이폰 200그룹 (전 그룹 5장, 검수 완결).
  학습 고정 = 아이폰 g104(4장) + 폐기장 낱장(기록 컷 제외 20장) — 10-23 사용자 지시.
- 그룹 수 쿼터 (val, test): 편용접 (2,2) · 작업 누락 (2,2) · 용락 (4,4) · 과볼록 (5,5) ·
  크레이터 크랙 (5,7) · 기공 (5,7) · 정상-only (5,7). 나머지 전부 train.
- 채움 순서 = 희귀 우선. 양쪽 기기에 있는 클래스는 갤럭시/아이폰 교대로 뽑아 기기 균형
  (해당 결함 장수 내림차순 · 동률은 part_groups 순서 — 무작위 없음, 결정적).
- v2·v3 와의 관계: v4 train·val 은 기존에 합산, v4 test 는 신규 봉인(test_v4 · 평가 1회성).
  검증·시험셋 증식 프로토콜(10/23)에 따라 가교 비교용 부분집합은 manifest 로 재계산 가능.
- 추출: EXIF 회전 → 라벨러 자르기(crop) 있으면 그 영역, 없으면 원본 전체 (v1~v3 동일).
- 파일명 접두사: dh4(아이폰) · gx4(갤럭시) · pg4(폐기장) — 기존 sw/dslr/sm/sw3/gx3 와 무충돌.

산출: dataset_v4\{train,val,test}\images\*.jpg + 매니페스트 3개 + SHA256SUMS.txt
"""
import csv
import hashlib
import json
import os
import sys
from collections import Counter

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261022"
OUT = os.path.join(ROOT, "dataset_v4")
ORIG_DIRS = ("iphone13_dh", "galaxy_s25_gs", "폐기장")
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
SHORT = {"labeling_iphone13_dh_1022": "dh4",
         "labeling_galaxy_s25_gs_1022": "gx4",
         "labeling_pegijang_1022": "pg4"}
# 클래스별 (val 그룹 수, test 그룹 수) — 채움 순서 그대로
# 10-23 사용자 확정(크랙 재검토 반영 후): 용락 15/8 · 과볼록 9/8 · 크랙 20/15(역전 방지 조정) · 기공 5/7
GROUP_TARGET = [("편용접", 2, 2), ("작업 누락", 2, 2), ("용락", 15, 8), ("과볼록", 9, 8),
                ("크레이터 크랙", 20, 15), ("기공", 5, 7)]
NORMAL_ONLY = (5, 7)

labels = {}
for r in csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig")):
    labels[(r["package"], int(r["id"]))] = r

groups = list(csv.DictReader(open(os.path.join(ROOT, "part_groups.csv"), encoding="utf-8-sig")))
pool, fixed = [], []
for g in groups:
    ids = [int(x) for x in g["실사용_id"].split()] if g["실사용_id"] else []
    if not ids:
        continue
    rec = {"no": g["part_no"], "pkg": g["package"], "ids": ids,
           "c": Counter(labels[(g["package"], i)]["label"] for i in ids), "set": None}
    (pool if g["분할풀"] == "분할 풀" else fixed).append(rec)

sums = {"val": Counter(), "test": Counter(), "train": Counter()}
grp_cnt = {"val": Counter(), "test": Counter()}

def assign(g, dst):
    g["set"] = dst
    for k, v in g["c"].items():
        sums[dst][k] += v
        if dst in grp_cnt and k != "정상":
            grp_cnt[dst][k] += 1

def device(g):
    return "gx" if "galaxy" in g["pkg"] else "dh"

for cls, n_val, n_test in GROUP_TARGET:
    for dst, tgt in (("val", n_val), ("test", n_test)):
        # 기기별 후보를 결함 장수 내림차순으로 준비해 교대로 뽑는다
        cand = {d: [g for g in pool if g["set"] is None and g["c"][cls] > 0 and device(g) == d]
                for d in ("gx", "dh")}
        for d in cand:
            cand[d].sort(key=lambda g: -g["c"][cls])
        turn = 0
        while grp_cnt[dst][cls] < tgt and (cand["gx"] or cand["dh"]):
            order = ("gx", "dh") if turn % 2 == 0 else ("dh", "gx")
            d = order[0] if cand[order[0]] else order[1]
            assign(cand[d].pop(0), dst)
            cand = {dd: [g for g in cand[dd] if g["set"] is None] for dd in cand}
            turn += 1

normal_only = [g for g in pool if g["set"] is None and all(k == "정상" for k in g["c"])]
n_val, n_test = NORMAL_ONLY
gx = [g for g in normal_only if device(g) == "gx"]
dh = [g for g in normal_only if device(g) == "dh"]
picked = []
turn = 0
while len(picked) < n_val + n_test and (gx or dh):
    order = (gx, dh) if turn % 2 == 0 else (dh, gx)
    src = order[0] if order[0] else order[1]
    picked.append(src.pop(0))
    turn += 1
for i, g in enumerate(picked):
    assign(g, "val" if i < n_val else "test")

for g in pool:
    if g["set"] is None:
        assign(g, "train")
for g in fixed:
    assign(g, "train")

# ── 이미지 추출 + 매니페스트 (v3 와 동일 체인) ──
cols = ["file", "split", "source", "package", "id", "orig_file", "part_no", "label", "label2",
        "memo", "crop_used", "crop", "orig_w", "orig_h", "out_w", "out_h", "labeler"]
manifests = {"train": [], "val": [], "test": []}
for g in pool + fixed:
    for iid in g["ids"]:
        r = labels[(g["pkg"], iid)]
        im = Image.open(FILE_INDEX[r["file"]])
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGB")
        w0, h0 = im.size
        crop_used = bool(r["crop"])
        if crop_used:
            c = json.loads(r["crop"])
            im = im.crop((round(c[0] * w0), round(c[1] * h0),
                          round((c[0] + c[2]) * w0), round((c[1] + c[3]) * h0)))
        fname = "%s_%04d.jpg" % (SHORT[g["pkg"]], iid)
        os.makedirs(os.path.join(OUT, g["set"], "images"), exist_ok=True)
        im.save(os.path.join(OUT, g["set"], "images", fname), quality=95)
        manifests[g["set"]].append({
            "file": fname, "split": g["set"], "source": SHORT[g["pkg"]], "package": g["pkg"],
            "id": iid, "orig_file": r["file"], "part_no": g["no"], "label": r["label"],
            "label2": r["label2"], "memo": r["memo"], "crop_used": int(crop_used), "crop": r["crop"],
            "orig_w": w0, "orig_h": h0, "out_w": im.size[0], "out_h": im.size[1],
            "labeler": r["labeler"]})

for split in ("train", "val", "test"):
    manifests[split].sort(key=lambda m: (m["source"], m["id"]))
    with open(os.path.join(OUT, "%s_manifest.csv" % split), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(manifests[split])

lines = []
for split in ("train", "val", "test"):
    for m in manifests[split]:
        p = os.path.join(OUT, split, "images", m["file"])
        lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + split + "/images/" + m["file"])
    p = os.path.join(OUT, "%s_manifest.csv" % split)
    lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + "%s_manifest.csv" % split)
open(os.path.join(OUT, "SHA256SUMS.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

def summarize(rs):
    n = Counter()
    for r in rs:
        n[r["label"]] += 1
        if r["label2"]:
            n[r["label2"] + "(보조)"] += 1
    return " · ".join("%s %d" % kv for kv in n.most_common())

for split in ("train", "val", "test"):
    ms = manifests[split]
    ps = {m["part_no"] for m in ms}
    dev = Counter(m["source"] for m in ms)
    print("%s: %d장 / %d그룹 (%s) — %s" % (split, len(ms), len(ps), dict(dev), summarize(ms)))
# 교차 검증: 그룹이 두 분할에 걸치는지
seen = {}
bad = 0
for split in ("train", "val", "test"):
    for m in manifests[split]:
        if m["part_no"] in seen and seen[m["part_no"]] != split:
            bad += 1
        seen[m["part_no"]] = split
print("그룹 분할 교차:", bad, "건")
