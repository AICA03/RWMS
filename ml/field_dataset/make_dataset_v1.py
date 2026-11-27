# -*- coding: utf-8 -*-
"""현장 데이터셋 v1 생성 — 시험셋 봉인 + 모델 입력 이미지 추출.

입력 (전부 C:\\data\\field_20261015):
- merged_labels.csv  : 라벨 정본 (merge_labels.py 산출)
- part_groups.csv    : 성우 아이폰 부품 그룹 정본 (part_grouping.py 산출)
- 원본 사진 폴더 3개

규칙 (팀 확정):
- 시험셋 = 성우 아이폰 유효 부품 69개 × 5장 = 345장. 봉인 후 학습에 사용 금지.
- 학습셋 = DSLR(2차) + 소민 아이폰 유지 전량. 부품 구조 불완전 → 시험셋 자격 없음.
- 제외: 라벨('라벨'=기록 컷), '삭제 요망', memo가 '보류'로 시작하는 행(#194 등).
- 추출: EXIF 회전 적용 → 자르기(crop, 0~1 비율)가 있으면 그 영역, 없으면 원본 전체 (10-17 확정).
- 좌표는 회전 적용 후 원본 기준 [x, y, w, h] 비율.

산출: dataset_v1\\{test,train}\\images\\*.jpg + test_manifest.csv + train_manifest.csv + SHA256SUMS.txt
"""
import csv
import hashlib
import json
import os
import sys

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261015"
OUT = os.path.join(ROOT, "dataset_v1")

SRC_DIR = {
    "labeling_iphone13pro_sungwoo": (os.path.join(ROOT, "아이폰13pro_성우"), "sw", "test"),
    "labeling_dslr_dahye": (os.path.join(ROOT, "DSLR_김다혜"), "dslr", "train"),
    "labeling_iphone13_somin": (os.path.join(ROOT, "아이폰13_소민"), "sm", "train"),
}

# 성우 부품 매핑 (id → 부품 번호). '확정'으로 시작하는 그룹만 유효 부품이다.
part_of = {}
valid_parts = set()
for r in csv.reader(open(os.path.join(ROOT, "part_groups.csv"), encoding="utf-8-sig")):
    if r[0] == "part_no":
        continue
    if r[1].startswith("확정"):
        valid_parts.add(r[0])
        for iid in r[5].split():
            part_of[int(iid)] = r[0]

rows = list(csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig")))
os.makedirs(os.path.join(OUT, "test", "images"), exist_ok=True)
os.makedirs(os.path.join(OUT, "train", "images"), exist_ok=True)

manifests = {"test": [], "train": []}
skipped = {"기록컷": 0, "삭제": 0, "보류": 0, "부품없음": 0}
for r in rows:
    pkg = r["package"]
    if pkg not in SRC_DIR:
        continue
    src_dir, short, split = SRC_DIR[pkg]
    if r["label"] == "라벨":
        skipped["기록컷"] += 1
        continue
    if r["label"] == "삭제 요망" or not r["label"]:
        skipped["삭제"] += 1
        continue
    if r["memo"].startswith("보류"):
        skipped["보류"] += 1
        continue
    iid = int(r["id"])
    part = part_of.get(iid, "") if split == "test" else ""
    if split == "test" and not part:
        skipped["부품없음"] += 1   # 유효 부품 밖의 성우 사진은 시험셋에 넣지 않는다
        continue

    im = Image.open(os.path.join(src_dir, r["file"]))
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w0, h0 = im.size
    crop_used = bool(r["crop"])
    if crop_used:
        c = json.loads(r["crop"])
        box = (round(c[0] * w0), round(c[1] * h0), round((c[0] + c[2]) * w0), round((c[1] + c[3]) * h0))
        im = im.crop(box)
    fname = "%s_%04d.jpg" % (short, iid)
    im.save(os.path.join(OUT, split, "images", fname), quality=95)
    manifests[split].append({
        "file": fname, "split": split, "source": short, "package": pkg, "id": iid,
        "orig_file": r["file"], "part_no": part, "label": r["label"], "label2": r["label2"],
        "memo": r["memo"], "crop_used": int(crop_used), "crop": r["crop"],
        "orig_w": w0, "orig_h": h0, "out_w": im.size[0], "out_h": im.size[1],
        "labeler": r["labeler"],
    })

cols = ["file", "split", "source", "package", "id", "orig_file", "part_no", "label", "label2",
        "memo", "crop_used", "crop", "orig_w", "orig_h", "out_w", "out_h", "labeler"]
for split in ("test", "train"):
    manifests[split].sort(key=lambda m: (m["source"], m["id"]))
    with open(os.path.join(OUT, "%s_manifest.csv" % split), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(manifests[split])

# 무결성 봉인
lines = []
for split in ("test", "train"):
    for m in manifests[split]:
        p = os.path.join(OUT, split, "images", m["file"])
        lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + split + "/images/" + m["file"])
    p = os.path.join(OUT, "%s_manifest.csv" % split)
    lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + "%s_manifest.csv" % split)
open(os.path.join(OUT, "SHA256SUMS.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

tp = {m["part_no"] for m in manifests["test"]}
print("시험셋:", len(manifests["test"]), "장 /", len(tp), "부품 (유효 부품", len(valid_parts), "개)")
print("학습셋:", len(manifests["train"]), "장 (dslr %d + sm %d)" % (
    sum(1 for m in manifests["train"] if m["source"] == "dslr"),
    sum(1 for m in manifests["train"] if m["source"] == "sm")))
print("제외:", skipped)
crop_counts = {s: sum(1 for m in manifests[s] if m["crop_used"]) for s in ("test", "train")}
print("자르기 사용:", crop_counts, "(나머지는 원본 전체)")
