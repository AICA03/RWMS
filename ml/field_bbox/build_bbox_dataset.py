# -*- coding: utf-8 -*-
"""비드 박스 검출용 데이터셋 빌드 — 크롭 전 원본 + 라벨러 비드 박스 (YOLO 형식).

입력:
- ml/field_dataset/{train,val,test}_manifest.csv  : 분할 정본 (현재 v2). 장수를 가정하지 않는다
  — 데이터가 추가 수집되면 매니페스트가 늘어나고, 이 스크립트는 재실행만 하면 된다.
- C:\\data\\field_20261015\\merged_labels.csv      : boxes 열 = 비드 박스 [x,y,w,h] 0~1,
  EXIF 회전 적용 원본 기준 (라벨링 웹도구 산출)
- 원본 사진 폴더 3개

처리:
- EXIF 회전 적용 → 긴 변 1280 초과면 1280으로 축소(비율 유지, 정규화 좌표라 라벨 불변)
  → images/{split}/, 박스는 YOLO 라벨(클래스 0=bead, 중심 xywh)로 labels/{split}/
- 검출기는 노이즈(배경·라벨 카드) 그대로 보고 배우는 것이 목적이므로 자르기는 적용하지 않는다.

산출: C:\\data\\field_20261015\\bbox_v2\\ + dataset.yaml + 통계 출력
"""
import csv
import json
import os
import sys

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261015"
REPO_DS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "field_dataset")
OUT = os.path.join(ROOT, "bbox_v2")
MAX_SIDE = 1280

SRC_DIR = {
    "labeling_iphone13pro_sungwoo": os.path.join(ROOT, "아이폰13pro_성우"),
    "labeling_dslr_dahye": os.path.join(ROOT, "DSLR_김다혜"),
    "labeling_iphone13_somin": os.path.join(ROOT, "아이폰13_소민"),
}

boxes_of = {}
for r in csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig")):
    if r["boxes"] and r["boxes"] != "[]":
        boxes_of[(r["package"], int(r["id"]))] = json.loads(r["boxes"])

stats = {}
for split in ("train", "val", "test"):
    man = os.path.join(REPO_DS, "%s_manifest.csv" % split)
    rows = list(csv.DictReader(open(man, encoding="utf-8-sig")))
    os.makedirs(os.path.join(OUT, "images", split), exist_ok=True)
    os.makedirs(os.path.join(OUT, "labels", split), exist_ok=True)
    n_img, n_box, missing = 0, 0, []
    box_counts = {}
    for r in rows:
        key = (r["package"], int(r["id"]))
        bs = boxes_of.get(key)
        if not bs:
            missing.append(r["file"])
            continue
        im = Image.open(os.path.join(SRC_DIR[r["package"]], r["orig_file"]))
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGB")
        if max(im.size) > MAX_SIDE:
            s = MAX_SIDE / max(im.size)
            im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
        base = os.path.splitext(r["file"])[0]
        im.save(os.path.join(OUT, "images", split, base + ".jpg"), quality=95)
        lines = []
        for b in bs:
            x, y, w, h = b
            lines.append("0 %.6f %.6f %.6f %.6f" % (x + w / 2, y + h / 2, w, h))
        open(os.path.join(OUT, "labels", split, base + ".txt"), "w").write("\n".join(lines) + "\n")
        n_img += 1
        n_box += len(bs)
        box_counts[len(bs)] = box_counts.get(len(bs), 0) + 1
    stats[split] = (n_img, n_box, box_counts, missing)

with open(os.path.join(OUT, "dataset.yaml"), "w", encoding="utf-8") as f:
    f.write("path: %s\ntrain: images/train\nval: images/val\nnames:\n  0: bead\n" % OUT.replace("\\", "/"))

for split, (n_img, n_box, bc, missing) in stats.items():
    print("%s: %d장 / 박스 %d개 / 이미지당 박스 분포 %s / 박스 없음 %d %s" % (
        split, n_img, n_box, dict(sorted(bc.items())), len(missing), missing[:5]))
print("산출:", OUT)
