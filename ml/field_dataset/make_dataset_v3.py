# -*- coding: utf-8 -*-
"""현장 데이터셋 v3 생성 — 3차 수집(10/20) 분할 (10-22 사용자 확정안).

입력 (전부 C:\\data\\field_20261020):
- merged_labels.csv : 라벨 정본 (merge_labels_1020.py 산출 · 1,594행 · 빈 라벨 0)
- part_groups.csv   : 부품 그룹 정본 (part_grouping_1020.py 산출)
- 원본 사진 폴더 3개 (iphone_13pro_sw · galaxy_s25_gs · 폐기장)

분할 규칙 (10-22 사용자 확정 — "비율이 아니라 평가셋 부족분 충족이 먼저"):
- 광수(갤럭시) 전량 + 폐기장 낱장 = 학습 고정.
- 성우 풀(본촬영 144 + 보류 라인 27 = 171그룹)에서 val·test 를 목표까지 채우고 나머지 전부 학습:
  목표 = val·test 각 기공 ≥15 · 크랙 ≥10 · 정상-only 5그룹.
  수동 배치 — 용락 3그룹: 82→val · 143→test · 122+123→train /
  과볼록 4그룹: 12·87→val · 76·br-9→test.
  충족은 해당 결함 장수 내림차순 그리디(무작위 없음 — part_groups 순서로 결정적).
- v2 와의 관계: v3 train·val 은 v2 train(229)·val(70)에 **합쳐서** 쓴다.
  v3 test 는 **신규 시험셋(test_v3)** — 기존 v2 test 275장 봉인(평가 1회성)과 별도 관리.
- 제외: 라벨('라벨'=기록 컷) · '삭제 요망' (그룹표의 실사용_id 가 이미 반영).
- 추출: EXIF 회전 적용 → 라벨러 자르기(crop)가 있으면 그 영역, 없으면 원본 전체 (v1 과 동일).
- 파일명 접두사는 2차와 충돌하지 않게 sw3/sw3b/gx3/gx3b.

산출: dataset_v3\\{train,val,test}\\images\\*.jpg + 매니페스트 3개 + SHA256SUMS.txt
"""
import csv
import hashlib
import json
import os
import sys
from collections import Counter

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261020"
OUT = os.path.join(ROOT, "dataset_v3")
ORIG_DIRS = ("iphone_13pro_sw", "galaxy_s25_gs", "폐기장")
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
SHORT = {"labeling_iphone13pro_sungwoo_1020": "sw3",
         "labeling_iphone13pro_sungwoo_boryu_1020": "sw3b",
         "labeling_galaxy_s25_gs_1020": "gx3",
         "labeling_galaxy_s25_gs_boryu_1020": "gx3b"}
TARGET = {"기공": 15, "크레이터 크랙": 10}
N_NORMAL_ONLY = 5
MANUAL = {"iphone13pro-82": "val", "iphone13pro-143": "test", "iphone13pro-122+123": "train",
          "iphone13pro-12": "val", "iphone13pro-87": "val",
          "iphone13pro-76": "test", "iphone13pro_br-9": "test"}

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

# ── 성우 풀 배정 (결정적 그리디) ──
sums = {"val": Counter(), "test": Counter(), "train": Counter()}

def assign(g, dst):
    g["set"] = dst
    for k, v in g["c"].items():
        sums[dst][k] += v

for g in pool:
    if g["no"] in MANUAL:
        assign(g, MANUAL[g["no"]])
for dst in ("val", "test"):
    for cls, tgt in TARGET.items():
        for g in sorted((g for g in pool if g["set"] is None and g["c"][cls] > 0),
                        key=lambda g: -g["c"][cls]):
            if sums[dst][cls] >= tgt:
                break
            assign(g, dst)
normal_only = [g for g in pool if g["set"] is None and all(k == "정상" for k in g["c"])]
for i, g in enumerate(normal_only[:N_NORMAL_ONLY * 2]):
    assign(g, "val" if i < N_NORMAL_ONLY else "test")
for g in pool:
    if g["set"] is None:
        assign(g, "train")
for g in fixed:
    assign(g, "train")

# ── 이미지 추출 + 매니페스트 ──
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
        short = SHORT[g["pkg"]]
        fname = "%s_%04d.jpg" % (short, iid)
        os.makedirs(os.path.join(OUT, g["set"], "images"), exist_ok=True)
        im.save(os.path.join(OUT, g["set"], "images", fname), quality=95)
        manifests[g["set"]].append({
            "file": fname, "split": g["set"], "source": short, "package": g["pkg"], "id": iid,
            "orig_file": r["file"], "part_no": g["no"], "label": r["label"], "label2": r["label2"],
            "memo": r["memo"], "crop_used": int(crop_used), "crop": r["crop"],
            "orig_w": w0, "orig_h": h0, "out_w": im.size[0], "out_h": im.size[1],
            "labeler": r["labeler"]})

for split in ("train", "val", "test"):
    manifests[split].sort(key=lambda m: (m["source"], m["id"]))
    with open(os.path.join(OUT, "%s_manifest.csv" % split), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(manifests[split])

# 무결성 봉인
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
    print("%s: %d장 / %d그룹 — %s" % (split, len(ms), len(ps), summarize(ms)))
print("성우 풀 배정 그룹:", {s: sum(1 for g in pool if g["set"] == s) for s in ("train", "val", "test")})
