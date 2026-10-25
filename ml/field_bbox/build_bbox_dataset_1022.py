# -*- coding: utf-8 -*-
"""비드 박스 검출 데이터셋 v4 빌드 — bbox_v3(2·3차) + 4차 수집 라벨 증설 (2026-10-24).

build_bbox_dataset_1020.py 의 후속. 기존 bbox_v3 산출물(train 1,341 / val 165 / val2nd 70)을
복사하고 4차분만 새로 굽는다.

구성:
- train += dataset_v4 train (부품 그룹 기준 — 폐기장 20·g104 포함)
- val   += dataset_v4 val (검증셋 증식 프로토콜 10-23)
- val2nd = 2차 70 고정 (10-19 수치와의 가교 비교 전용)
- 제외  = dataset_v4 test 170 — 검출 학습·검증에서도 쓰지 않는다 (봉인 유지, v3 와 동일 원칙)

산출: C:/data/field_20261022/bbox_v4/ + dataset.yaml + manifest_bbox_v4.csv
"""
import csv
import json
import os
import shutil
import sys

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")

R3 = "C:/data/field_20261020"
R4 = "C:/data/field_20261022"
SRC3 = os.path.join(R3, "bbox_v3")
OUT = os.path.join(R4, "bbox_v4")
MAX_SIDE = 1280
TAG = {"labeling_iphone13_dh_1022": "b4_dh", "labeling_galaxy_s25_gs_1022": "b4_gx",
       "labeling_pegijang_1022": "b4_pg"}
ORIG_DIRS = ("iphone13_dh", "galaxy_s25_gs", "폐기장")
FILE_INDEX = {f: os.path.join(R4, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(R4, d))}

labels = {}
for r in csv.DictReader(open(os.path.join(R4, "merged_labels.csv"), encoding="utf-8-sig")):
    labels[(r["package"], int(r["id"]))] = r

# dataset_v4 매니페스트가 분할 정본
split_rows = {"train": [], "val": []}
excluded = 0
for split in ("train", "val", "test"):
    for r in csv.DictReader(open(os.path.join(R4, "dataset_v4", "%s_manifest.csv" % split),
                                 encoding="utf-8-sig")):
        if split == "test":
            excluded += 1
            continue
        split_rows[split].append(r)

for sp in ("train", "val", "val2nd"):
    os.makedirs(os.path.join(OUT, "images", sp), exist_ok=True)
    os.makedirs(os.path.join(OUT, "labels", sp), exist_ok=True)

manifest = []
copied = {}
for sp in ("train", "val", "val2nd"):
    n = 0
    for f in sorted(os.listdir(os.path.join(SRC3, "images", sp))):
        base = os.path.splitext(f)[0]
        shutil.copy2(os.path.join(SRC3, "images", sp, f), os.path.join(OUT, "images", sp, f))
        shutil.copy2(os.path.join(SRC3, "labels", sp, base + ".txt"),
                     os.path.join(OUT, "labels", sp, base + ".txt"))
        manifest.append({"file": f, "split": sp, "collection": "2nd/3rd", "package": "",
                         "id": "", "orig_file": ""})
        n += 1
    copied[sp] = n

no_box, n4 = [], {"train": 0, "val": 0}
nbox = {"train": 0, "val": 0}
for sp in ("train", "val"):
    for r in split_rows[sp]:
        key = (r["package"], int(r["id"]))
        row = labels[key]
        if not row["boxes"].strip() or row["boxes"] == "[]":
            no_box.append((sp, r["package"], r["id"], row["label"]))
            continue
        im = ImageOps.exif_transpose(Image.open(FILE_INDEX[row["file"]]))
        if im.mode != "RGB":
            im = im.convert("RGB")
        if max(im.size) > MAX_SIDE:
            s = MAX_SIDE / max(im.size)
            im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
        name = "%s_%04d.jpg" % (TAG[r["package"]], int(r["id"]))
        im.save(os.path.join(OUT, "images", sp, name), quality=95)
        boxes = json.loads(row["boxes"])
        lines = ["0 %.6f %.6f %.6f %.6f" % (x + w / 2, y + h / 2, w, h) for x, y, w, h in boxes]
        open(os.path.join(OUT, "labels", sp, os.path.splitext(name)[0] + ".txt"), "w").write(
            "\n".join(lines) + "\n")
        manifest.append({"file": name, "split": sp, "collection": "4th",
                         "package": r["package"], "id": r["id"], "orig_file": row["file"]})
        n4[sp] += 1
        nbox[sp] += len(boxes)

with open(os.path.join(OUT, "dataset.yaml"), "w", encoding="utf-8") as f:
    f.write("path: %s\ntrain: images/train\nval: images/val\nnames:\n  0: bead\n"
            % OUT.replace("\\", "/"))
with open(os.path.join(OUT, "manifest_bbox_v4.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["file", "split", "collection", "package", "id", "orig_file"])
    w.writeheader()
    w.writerows(manifest)

print("기존 복사    : train %d / val %d / val2nd %d" % (copied["train"], copied["val"], copied["val2nd"]))
print("4차 신규     : train %d (박스 %d) / val %d (박스 %d)" % (n4["train"], nbox["train"], n4["val"], nbox["val"]))
print("4차 test 제외: %d (봉인 유지)" % excluded)
print("박스 없는 행 : %d %s" % (len(no_box), no_box[:8]))
for sp in ("train", "val", "val2nd"):
    i = len(os.listdir(os.path.join(OUT, "images", sp)))
    l = len(os.listdir(os.path.join(OUT, "labels", sp)))
    print("  %-6s 이미지 %4d / 라벨 %4d" % (sp, i, l))
print("산출:", OUT)
