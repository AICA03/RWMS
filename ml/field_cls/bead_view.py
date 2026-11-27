# -*- coding: utf-8 -*-
"""비드 박스 기준 입력 — 학습(train_field_struct.py)과 평가(eval_field_cls.py)가 같은 함수를 쓴다 (11/18 구조 비교).

  mask  (A 검정 블록): 4:3 크롭은 그대로 두고 비드 박스(+여유) 밖을 검정으로 덮는다. 크기는 안 바뀐다.
  tight (B 가변 입력): 비드 박스(+여유)만 잘라 원본 화소 그대로 쓴다. max_pixels 를 주면 그보다 큰 사진만 비율을 지켜 줄인다.
                       fit_box=(W, H) 를 주면 가로 · 세로가 그 안에 들어가게만 비율을 지켜 줄인다(11/20 — 보통 묶음은 묶음 안
                       가장 큰 가로 × 가장 큰 세로로 채워지므로 화소 상한만으로는 메모리를 못 막는다).

박스 표는 make_bead_boxes.py 가 만든다(파일명 · 크롭 안 좌표 0~1 · 원본 화소 크기 tw · th).
"""
from __future__ import annotations

import csv
import os
import re

_REP = re.compile(r"__r\d+(?=\.[^.]+$)")  # 반복 사본 이름(xxx__r3.jpg) → 원래 파일명(xxx.jpg)


def base_name(path):
    return _REP.sub("", os.path.basename(str(path)))


def load_boxes(csv_path):
    """{파일명: (x0, y0, x1, y1, tw, th)}"""
    with open(csv_path, encoding="utf-8-sig") as f:
        return {r["file"]: (float(r["x0"]), float(r["y0"]), float(r["x1"]), float(r["y1"]), int(r["tw"]), int(r["th"]))
                for r in csv.DictReader(f)}


def tight_size(w, h, max_pixels=0, fit_box=None):
    """tight 입력의 가로·세로(px) — 화소 수가 상한을 넘거나 가로·세로가 fit_box 를 넘으면 비율을 지켜 줄인 크기.
    묶음(버킷) 구성도 이 크기로 한다."""
    s = 1.0
    if max_pixels and w * h > max_pixels:
        s = min(s, (max_pixels / float(w * h)) ** 0.5)
    if fit_box:
        s = min(s, fit_box[0] / float(w), fit_box[1] / float(h))
    if s < 1.0:
        return max(1, int(round(w * s))), max(1, int(round(h * s)))
    return w, h


def bead_view(pil, box, mode, max_pixels=0, fit_box=None):
    """PIL 크롭 이미지 → 비드 박스 기준 입력(PIL)."""
    from PIL import Image

    W, H = pil.size
    x0, y0 = max(0, int(round(box[0] * W))), max(0, int(round(box[1] * H)))
    x1, y1 = min(W, int(round(box[2] * W))), min(H, int(round(box[3] * H)))
    assert x1 > x0 and y1 > y0, "빈 박스: %s" % (box,)
    bead = pil.crop((x0, y0, x1, y1))
    if mode == "mask":
        out = Image.new("RGB", (W, H))  # 검정
        out.paste(bead, (x0, y0))
        return out
    assert mode == "tight", mode
    size = tight_size(bead.size[0], bead.size[1], max_pixels, fit_box)
    return bead if size == bead.size else bead.resize(size, Image.BILINEAR)
