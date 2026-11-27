# -*- coding: utf-8 -*-
"""비드 박스 검출 데이터셋 v3 빌드 — 2차(기존 bbox_v2) + 3차 수집 라벨 증설.

build_bbox_dataset.py(2차 전용)의 후속. 2차분은 이미 구운 bbox_v2 산출물을 복사하고,
3차분만 새로 굽는다.

구성 (2026-10-22):
- train = 2차 train 229 + 3차 박스 행 1,112
- val   = 2차 val 70 + 3차 분류 검증셋 95 = **165장** (2026-10-22 팀장 결정: 70장은 너무 적다)
          manifest 의 collection 열로 2nd/3rd 를 쪼갤 수 있다 → 10-19 수치와의 비교는 2nd 70장
          부분집합으로 계산한다
- 제외  = 3차 분류 **시험셋 120장은 검출에서도 쓰지 않는다**. 검출이 그 사진을 보면
          검출→크롭→분류 2단 평가에서 시험셋이 오염된다.

산출: C:\data\field_20261020\bbox_v3\ + dataset.yaml + manifest_bbox_v3.csv
"""
import csv
import json
import os
import shutil
import sys

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")

R2 = r"C:\data\field_20261015"          # 2차
R3 = r"C:\data\field_20261020"          # 3차
OUT = os.path.join(R3, "bbox_v3")
MAX_SIDE = 1280

SRC3 = [os.path.join(R3, d) for d in ("iphone_13pro_sw", "galaxy_s25_gs", "폐기장")]
PKG_TAG = {
    "labeling_iphone13pro_sungwoo_1020": "sw",
    "labeling_iphone13pro_sungwoo_boryu_1020": "swb",
    "labeling_galaxy_s25_gs_1020": "gx",
    "labeling_galaxy_s25_gs_boryu_1020": "gxb",
}


def exclude_keys():
    """3차 분류 검증셋·시험셋의 (package, id) — 검출 학습에서 뺀다."""
    out = {}
    for split in ("val", "test"):
        path = os.path.join(R3, "dataset_v3", "%s_manifest.csv" % split)
        for r in csv.DictReader(open(path, encoding="utf-8-sig")):
            out[(r["package"], int(r["id"]))] = split
    return out


def index_sources():
    idx = {}
    for d in SRC3:
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if os.path.isfile(p):
                idx.setdefault(f, p)
    return idx


def bake(src, dst):
    im = ImageOps.exif_transpose(Image.open(src))
    if im.mode != "RGB":
        im = im.convert("RGB")
    if max(im.size) > MAX_SIDE:
        s = MAX_SIDE / max(im.size)
        im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
    im.save(dst, quality=95)


def write_label(path, boxes):
    lines = ["0 %.6f %.6f %.6f %.6f" % (x + w / 2, y + h / 2, w, h) for x, y, w, h in boxes]
    open(path, "w").write("\n".join(lines) + "\n")


for split in ("train", "val"):
    os.makedirs(os.path.join(OUT, "images", split), exist_ok=True)
    os.makedirs(os.path.join(OUT, "labels", split), exist_ok=True)

manifest = []

# ---- 2차: 기존 bbox_v2 산출물 복사 (train 229 / val 70) ----
copied = {}
for split in ("train", "val"):
    n = 0
    for f in sorted(os.listdir(os.path.join(R2, "bbox_v2", "images", split))):
        base = os.path.splitext(f)[0]
        shutil.copy2(os.path.join(R2, "bbox_v2", "images", split, f),
                     os.path.join(OUT, "images", split, f))
        shutil.copy2(os.path.join(R2, "bbox_v2", "labels", split, base + ".txt"),
                     os.path.join(OUT, "labels", split, base + ".txt"))
        manifest.append({"file": f, "split": split, "collection": "2nd",
                         "package": "", "id": "", "orig_file": ""})
        n += 1
    copied[split] = n

# ---- 3차: merged_labels.csv 의 박스 행에서 새로 굽기 ----
excl = exclude_keys()
idx = index_sources()
rows3 = list(csv.DictReader(open(os.path.join(R3, "merged_labels.csv"), encoding="utf-8-sig")))
box_rows = [r for r in rows3 if r["boxes"].strip() not in ("", "[]")]

missing_src, n3 = [], {"train": 0, "val": 0, "skipped_test": 0}
nbox = {"train": 0, "val": 0}
for r in box_rows:
    key = (r["package"], int(r["id"]))
    where = excl.get(key)
    if where == "test":
        n3["skipped_test"] += 1
        continue
    split = "val" if where == "val" else "train"
    src = idx.get(r["file"])
    if src is None:
        missing_src.append(r["file"])
        continue
    name = "b3_%s_%04d.jpg" % (PKG_TAG[r["package"]], int(r["id"]))
    bake(src, os.path.join(OUT, "images", split, name))
    boxes = json.loads(r["boxes"])
    write_label(os.path.join(OUT, "labels", split, os.path.splitext(name)[0] + ".txt"), boxes)
    manifest.append({"file": name, "split": split, "collection": "3rd",
                     "package": r["package"], "id": r["id"], "orig_file": r["file"]})
    n3[split] += 1
    nbox[split] += len(boxes)

with open(os.path.join(OUT, "dataset.yaml"), "w", encoding="utf-8") as f:
    f.write("path: %s\ntrain: images/train\nval: images/val\nnames:\n  0: bead\n"
            % OUT.replace("\\", "/"))

with open(os.path.join(OUT, "manifest_bbox_v3.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["file", "split", "collection", "package", "id", "orig_file"])
    w.writeheader()
    w.writerows(manifest)

print("2차 복사      : train %d / val %d" % (copied["train"], copied["val"]))
print("3차 신규      : train %d (박스 %d) / val 추가 %d (박스 %d)"
      % (n3["train"], nbox["train"], n3["val"], nbox["val"]))
print("3차 시험셋 제외: %d (분류 test_v3 봉인 유지)" % n3["skipped_test"])
print("원본 못 찾음  : %d %s" % (len(missing_src), missing_src[:5]))
for split in ("train", "val"):
    i = len(os.listdir(os.path.join(OUT, "images", split)))
    l = len(os.listdir(os.path.join(OUT, "labels", split)))
    print("  %-5s 이미지 %4d / 라벨 %4d" % (split, i, l))
print("산출:", OUT)
