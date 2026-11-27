# -*- coding: utf-8 -*-
"""4:3 크롭을 정사각으로 왜곡 리사이즈한 사본 데이터셋 생성 — 가로세로비 4-arm 의 stretch arm.

사용법 (파드):
  python3 make_stretch_copies.py --src /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 \
      /data/field_cls/dataset_v4 --out /data/field_cls/dataset_v234str

내용 손실 0 · 여백 0 · 형상 왜곡(긴 변 기준 정사각으로 늘림). 원본 해상도에서 수행하므로
어떤 입력 해상도 실험에도 재사용된다. 출력은 매니페스트 루트 규격(make_letterbox_copies 와 동일).
"""
from __future__ import annotations

import argparse
import csv
import os

from PIL import Image, ImageOps


def stretch_square(im):
    side = max(im.size)
    return im.resize((side, side), Image.BILINEAR)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", nargs="+", required=True, help="dataset_vN 루트 (복수면 병합)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--splits", nargs="+", default=["train", "val"])
    args = ap.parse_args()

    for split in args.splits:
        out_img = os.path.join(args.out, split, "images")
        os.makedirs(out_img, exist_ok=True)
        fieldnames, rows_all = [], []
        n_made = 0
        for src in args.src:
            with open(os.path.join(src, "%s_manifest.csv" % split), encoding="utf-8-sig") as f:
                rd = csv.DictReader(f)
                for name in rd.fieldnames:
                    if name not in fieldnames:
                        fieldnames.append(name)
                for r in rd:
                    rows_all.append(r)
                    sp = os.path.join(src, split, "images", r["file"])
                    dp = os.path.join(out_img, r["file"])
                    if os.path.isfile(dp):
                        continue
                    im = ImageOps.exif_transpose(Image.open(sp)).convert("RGB")
                    stretch_square(im).save(dp, quality=95)
                    n_made += 1
        with open(os.path.join(args.out, "%s_manifest.csv" % split), "w", newline="",
                  encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
            w.writeheader()
            w.writerows(rows_all)
        print("%s: 매니페스트 %d행 · 신규 왜곡 사본 %d장" % (split, len(rows_all), n_made))


if __name__ == "__main__":
    main()
