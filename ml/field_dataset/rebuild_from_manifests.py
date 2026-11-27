# -*- coding: utf-8 -*-
"""매니페스트로 현장 데이터셋 재구성 — 원본 사진 폴더 + 깃 manifests_vN/ 만으로 dataset_vN 을 다시 만든다.

사용: python rebuild_from_manifests.py <manifests 폴더> <출력 폴더> <원본 폴더 1> [원본 폴더 2 ...]
  예: python rebuild_from_manifests.py ml/field_dataset/manifests_v5 D:/dataset_v5 D:/5차/iphone13_dh D:/5차/galaxy25_gs D:/5차/폐기장
      (세 폴더를 담은 상위 폴더 하나를 줘도 된다 — 하위를 재귀로 뒤진다)
- 매니페스트의 orig_file(파일명)로 원본을 찾는다 — 폴더 이름은 상관없다(갤럭시·아이폰·폐기장 세 폴더 그대로 두면 된다).
  매니페스트가 가리키는 파일명이 두 곳에 있으면 중단한다.
- 추출 규칙은 make_dataset_v3~v5 와 동일: EXIF 회전 → RGB → crop(x,y,w,h 정규화, round) → JPEG quality 95.
- 끝나면 manifests 폴더의 SHA256SUMS.txt 와 대조한다. Pillow 버전이 다르면 JPEG 바이트가 달라 해시가 어긋날 수 있다 —
  그때는 크기(out_w·out_h) 일치로 확인하고, 해시까지 맞춰야 하면 Pillow 를 생성 당시 버전(v5: 12.3.0)으로 맞춘다.
- 검증: v5 는 원본 3폴더에서 이 스크립트로 1,423장 전부 해시 일치(10/29, Pillow 12.3.0, 약 3분).
산출: <출력 폴더>/{train,val,test}/images/*.jpg + 매니페스트 3개 + SHA256SUMS.txt (dataset_vN.zip 과 같은 구성)
"""
import csv
import hashlib
import json
import os
import shutil
import sys

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
if len(sys.argv) < 4:
    sys.exit(__doc__)
MDIR, OUT, SRCS = sys.argv[1], sys.argv[2], sys.argv[3:]

rows = {s: list(csv.DictReader(open(os.path.join(MDIR, s + "_manifest.csv"), encoding="utf-8-sig")))
        for s in ("train", "val", "test")}
needed = {r["orig_file"] for rs in rows.values() for r in rs}
index = {}
for src in SRCS:
    for d, _, files in os.walk(src):
        for f in files:
            if f not in needed:
                continue
            if f in index:
                sys.exit("같은 파일명이 두 곳에 있음: %s / %s" % (index[f], os.path.join(d, f)))
            index[f] = os.path.join(d, f)
missing = sorted(needed - set(index))
if missing:
    sys.exit("원본에 없는 파일 %d개 (예: %s) — 원본 루트를 확인" % (len(missing), ", ".join(missing[:5])))

sums = {}
sums_path = os.path.join(MDIR, "SHA256SUMS.txt")
if os.path.exists(sums_path):
    for line in open(sums_path, encoding="utf-8"):
        h, _, rel = line.rstrip("\r\n").partition("  ")
        sums[rel] = h

n = ok = bad = size_bad = 0
for split, rs in rows.items():
    os.makedirs(os.path.join(OUT, split, "images"), exist_ok=True)
    for r in rs:
        im = ImageOps.exif_transpose(Image.open(index[r["orig_file"]]))
        if im.mode != "RGB":
            im = im.convert("RGB")
        w0, h0 = im.size
        if r["crop_used"] == "1":
            c = json.loads(r["crop"])
            im = im.crop((round(c[0] * w0), round(c[1] * h0),
                          round((c[0] + c[2]) * w0), round((c[1] + c[3]) * h0)))
        dst = os.path.join(OUT, split, "images", r["file"])
        im.save(dst, quality=95)
        n += 1
        if im.size != (int(r["out_w"]), int(r["out_h"])):
            size_bad += 1
            print("크기 불일치:", r["file"], im.size, (r["out_w"], r["out_h"]))
        rel = split + "/images/" + r["file"]
        if rel in sums:
            same = hashlib.sha256(open(dst, "rb").read()).hexdigest() == sums[rel]
            ok += same
            bad += not same
    shutil.copy2(os.path.join(MDIR, split + "_manifest.csv"), os.path.join(OUT, split + "_manifest.csv"))
if sums:
    shutil.copy2(sums_path, os.path.join(OUT, "SHA256SUMS.txt"))

print("이미지 %d장 생성 · 크기 불일치 %d · 해시 일치 %d · 해시 불일치 %d (대조 항목 %d)"
      % (n, size_bad, ok, bad, ok + bad))
if size_bad:
    sys.exit("크기가 어긋난 파일이 있다 — 원본이 다르거나 EXIF 처리가 다르다. 결과를 쓰지 말 것.")
if bad:
    print("해시 불일치는 Pillow 버전(JPEG 인코더) 차이일 수 있다. 크기가 전부 맞으면 분할·크롭은 동일하다.")
