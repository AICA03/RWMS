# -*- coding: utf-8 -*-
"""현장 데이터셋 v8 증분 추출 — manifests_v8 의 8차(train 고정 813장)만 추출한다.

v8 은 재분할이 아니라 v7 + 8차 train 편입(11-06 팀장 승인)이므로 v7 추출본(dataset_v7,
서버 SHA 검증본 존재)은 재사용하고, 이 스크립트는 8차 증분만 만든다. 체인은
make_dataset_v7.py 와 동일(EXIF 회전 → RGB → 라벨러 자르기 → JPEG q95), 태그 dh8/sw8/pg8.

- 산출: C:\\data\\dataset_v8add\\train\\images + train_manifest.csv + 빈 val_manifest.csv
  + SHA256SUMS.txt. 기대 장수 = train 813 (불일치 시 실패)
- ds 빌드(서버): build_cls_dataset.py --src dataset_v7 dataset_v8add --out ds_v8 --splits train val
"""
import csv
import hashlib
import json
import os
import sys
from collections import Counter

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
DATA = r"C:/data"
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manifests_v8")
OUT = os.path.join(DATA, "dataset_v8add")
EXPECT = 813

TAG = {"labeling_iphone13_dh_1103": "dh8", "labeling_iphone13pro_sw_1103": "sw8",
       "labeling_폐기장_1103": "pg8"}
ORIG_DIRS = ("iphone13_dh", "iphone13pro_sw", "폐기장")
index = {}
for d in ORIG_DIRS:
    dp = os.path.join(DATA, "field_20261103", d)
    for f in os.listdir(dp):
        index[f] = os.path.join(dp, f)

COLS = ["file", "split", "source", "package", "id", "orig_file", "part_no", "label", "label2",
        "label3", "crop_used", "crop", "orig_w", "orig_h", "out_w", "out_h", "side", "labeler"]
with open(os.path.join(SRC, "train_manifest.csv"), encoding="utf-8-sig", newline="") as f:
    rows = [r for r in csv.DictReader(f) if r["round"] == "8차"]
assert len(rows) == EXPECT, "8차 train %d != %d" % (len(rows), EXPECT)

os.makedirs(os.path.join(OUT, "train", "images"), exist_ok=True)
os.makedirs(os.path.join(OUT, "val", "images"), exist_ok=True)
out_rows = []
for r in rows:
    im = Image.open(index[r["file"]])
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w0, h0 = im.size
    crop_used = bool(r["crop"].strip())
    if crop_used:
        c = json.loads(r["crop"])
        im = im.crop((round(c[0] * w0), round(c[1] * h0),
                      round((c[0] + c[2]) * w0), round((c[1] + c[3]) * h0)))
    fname = "%s_%04d.jpg" % (TAG[r["package"]], int(r["id"]))
    im.save(os.path.join(OUT, "train", "images", fname), quality=95)
    out_rows.append({"file": fname, "split": "train", "source": TAG[r["package"]], "package": r["package"],
                     "id": int(r["id"]), "orig_file": r["file"], "part_no": r["part_no"],
                     "label": r["label"], "label2": r["label2"], "label3": r["label3"],
                     "crop_used": int(crop_used), "crop": r["crop"], "orig_w": w0, "orig_h": h0,
                     "out_w": im.size[0], "out_h": im.size[1], "side": r["side"],
                     "labeler": r["labeler"]})
out_rows.sort(key=lambda m: (m["source"], m["id"]))
with open(os.path.join(OUT, "train_manifest.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    w.writerows(out_rows)
with open(os.path.join(OUT, "val_manifest.csv"), "w", encoding="utf-8-sig", newline="") as f:
    csv.DictWriter(f, fieldnames=COLS).writeheader()   # 빈 val — 병합 빌드용
print("train", len(out_rows), dict(Counter(m["label"] for m in out_rows).most_common()))

lines = []
for m in out_rows:
    p = os.path.join(OUT, "train", "images", m["file"])
    lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  train/images/" + m["file"])
for name in ("train_manifest.csv", "val_manifest.csv"):
    lines.append(hashlib.sha256(open(os.path.join(OUT, name), "rb").read()).hexdigest() + "  " + name)
open(os.path.join(OUT, "SHA256SUMS.txt"), "w", encoding="utf-8").write(chr(10).join(lines) + chr(10))
print("SHA256SUMS %d행 · 완료" % len(lines))
