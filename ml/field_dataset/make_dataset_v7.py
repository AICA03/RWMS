# -*- coding: utf-8 -*-
"""현장 데이터셋 v7 생성 — manifests_v7(확정 분할) 기반 이미지 추출.

분할은 make_manifests_v7.py 가 확정(11-05 팀장 승인, 시드 42)했고, 이 스크립트는
그 매니페스트를 그대로 읽어 추출만 한다 (v3~v6 과 동일 체인: EXIF 회전 → RGB →
라벨러 자르기(crop, 회전 후 원본 0~1 비율) → JPEG q95).

- 파일명 = {태그}_{원본 id:04d}.jpg — 태그는 차수×기기 고유(dh7, gx5, dslr2 …)라 전역 유일
- 산출: C:\\data\\dataset_v7\\{train,val,test}\\images + 매니페스트 3개(label3·side 포함)
  + SHA256SUMS.txt. 기대 장수 = train 6,083 · val 825 · test 720 (불일치 시 실패)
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
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manifests_v7")
OUT = os.path.join(DATA, "dataset_v7")
EXPECT = {"train": 6083, "val": 825, "test": 720}

TAG = {
    "labeling_dslr_dahye": "dslr2", "labeling_iphone13_somin": "sm2",
    "labeling_iphone13pro_sungwoo": "sw2",
    "labeling_galaxy_s25_gs_1020": "gx3", "labeling_galaxy_s25_gs_boryu_1020": "gx3b",
    "labeling_iphone13pro_sungwoo_1020": "sw3", "labeling_iphone13pro_sungwoo_boryu_1020": "sw3b",
    "labeling_iphone13_dh_1022": "dh4", "labeling_galaxy_s25_gs_1022": "gx4", "labeling_pegijang_1022": "pg4",
    "labeling_iphone13_dh_1027": "dh5", "labeling_galaxy25_gs_1027": "gx5", "labeling_폐기장_1027": "pg5",
    "labeling_iphone13_dh_1029": "dh6", "labeling_galaxy25_gs_1029v2": "gx6", "labeling_폐기장_1029": "pg6",
    "labeling_iphone13_dh_1102": "dh7", "labeling_iphone13pro_sw_1102": "sw7",
}
# 차수 폴더별 원본 사진 디렉토리 (2차는 패키지별 전용 폴더)
ORIG = {
    "field_20261015": {"labeling_iphone13pro_sungwoo": "아이폰13pro_성우",
                       "labeling_dslr_dahye": "DSLR_김다혜",
                       "labeling_iphone13_somin": "아이폰13_소민"},
    "field_20261020": ("iphone_13pro_sw", "galaxy_s25_gs", "폐기장"),
    "field_20261022": ("iphone13_dh", "galaxy_s25_gs", "폐기장"),
    "field_20261027": ("iphone13_dh", "galaxy25_gs", "폐기장"),
    "field_20261029": ("Iphone13_dh", "Galaxy_25_gs", "폐기장"),
    "field_20261102": ("iphone13_dh", "iphone13pro_sw"),
}

index = {}  # (folder, package, file) -> 원본 경로
for folder, spec in ORIG.items():
    root = os.path.join(DATA, folder)
    if isinstance(spec, dict):
        for pkg, d in spec.items():
            dp = os.path.join(root, d)
            for f in os.listdir(dp):
                index[(folder, pkg, f)] = os.path.join(dp, f)
    else:
        by_name = {}
        for d in spec:
            dp = os.path.join(root, d)
            if not os.path.isdir(dp):
                continue
            for f in os.listdir(dp):
                by_name[f] = os.path.join(dp, f)
        index[(folder, None)] = by_name

COLS = ["file", "split", "source", "package", "id", "orig_file", "part_no", "label", "label2",
        "label3", "crop_used", "crop", "orig_w", "orig_h", "out_w", "out_h", "side", "labeler"]
manifests = {}
for split in ("train", "val", "test"):
    with open(os.path.join(SRC, "%s_manifest.csv" % split), encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == EXPECT[split], "%s %d != %d" % (split, len(rows), EXPECT[split])
    out_rows = []
    os.makedirs(os.path.join(OUT, split, "images"), exist_ok=True)
    for r in rows:
        folder, pkg = r["source"], r["package"]
        src = index.get((folder, pkg, r["file"])) or index.get((folder, None), {}).get(r["file"])
        if src is None:
            raise FileNotFoundError("%s %s %s" % (folder, pkg, r["file"]))
        im = Image.open(src)
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGB")
        w0, h0 = im.size
        crop_used = bool(r["crop"].strip())
        if crop_used:
            c = json.loads(r["crop"])
            im = im.crop((round(c[0] * w0), round(c[1] * h0),
                          round((c[0] + c[2]) * w0), round((c[1] + c[3]) * h0)))
        fname = "%s_%04d.jpg" % (TAG[pkg], int(r["id"]))
        im.save(os.path.join(OUT, split, "images", fname), quality=95)
        out_rows.append({"file": fname, "split": split, "source": TAG[pkg], "package": pkg,
                         "id": int(r["id"]), "orig_file": r["file"], "part_no": r["part_no"],
                         "label": r["label"], "label2": r["label2"], "label3": r["label3"],
                         "crop_used": int(crop_used), "crop": r["crop"], "orig_w": w0, "orig_h": h0,
                         "out_w": im.size[0], "out_h": im.size[1], "side": r["side"],
                         "labeler": r["labeler"]})
    out_rows.sort(key=lambda m: (m["source"], m["id"]))
    with open(os.path.join(OUT, "%s_manifest.csv" % split), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(out_rows)
    manifests[split] = out_rows
    dist = Counter(m["label"] for m in out_rows)
    print(split, len(out_rows), dict(dist.most_common()))

lines = []
for split in ("train", "val", "test"):
    for m in manifests[split]:
        p = os.path.join(OUT, split, "images", m["file"])
        lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + split + "/images/" + m["file"])
    p = os.path.join(OUT, "%s_manifest.csv" % split)
    lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + "%s_manifest.csv" % split)
open(os.path.join(OUT, "SHA256SUMS.txt"), "w", encoding="utf-8").write(chr(10).join(lines) + chr(10))
print("SHA256SUMS %d행 · 완료" % len(lines))
