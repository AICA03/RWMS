# -*- coding: utf-8 -*-
"""4:3 크롭을 정사각 캔버스에 패딩(114 회색)한 사본 데이터셋 생성 — 가로세로비 실험용.

사용법 (파드):
  python3 make_letterbox_copies.py --src /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 \
      --out /data/field_cls/dataset_v23pad

출력은 매니페스트 루트 규격(out/{split}/images + out/{split}_manifest.csv 병합본)이라
build_cls_dataset.py 와 eval_field_cls.py 를 수정 없이 그대로 쓸 수 있다.
패딩을 리사이즈 없이 원본 해상도에서 하므로 어떤 입력 해상도 실험에도 재사용된다.
"""
from __future__ import annotations

import argparse
import csv
import os

from PIL import Image, ImageOps

PAD_COLOR = (114, 114, 114)  # YOLO letterbox 관례값


def pad_square(im):
    w, h = im.size
    side = max(w, h)
    canvas = Image.new("RGB", (side, side), PAD_COLOR)
    canvas.paste(im, ((side - w) // 2, (side - h) // 2))
    return canvas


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
                    pad_square(im).save(dp, quality=95)
                    n_made += 1
        with open(os.path.join(args.out, "%s_manifest.csv" % split), "w", newline="",
                  encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, restval="")
            w.writeheader()
            w.writerows(rows_all)
        print("%s: 매니페스트 %d행 · 신규 패딩 사본 %d장" % (split, len(rows_all), n_made))


if __name__ == "__main__":
    main()
