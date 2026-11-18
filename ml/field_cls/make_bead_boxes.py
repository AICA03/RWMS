# -*- coding: utf-8 -*-
r"""비드 박스 표 만들기 — 추출본(4:3 크롭 이미지) 안에서 비드 박스가 어디인지를 파일명 기준으로 적는다.

11/18 팀장 지시 구조 비교(검정 블록 A · 가변 입력 B)용. 분류 추출본은 라벨러 자르기(crop)로 이미 잘린 사진이라,
원본 기준인 매니페스트의 박스를 "크롭 안 좌표(0~1)"로 옮겨 둔다. 여유 = 박스 사방 50px(원본 화소 — 기존 자르기 규칙의
편측 여백과 같은 값), 크롭 밖으로 나가면 크롭 경계에서 자른다.

- 박스가 여러 개면 크롭과 가장 많이 겹치는 것 하나(라벨러가 고른 비드).
- 자르기가 비어 있는 행(원본 전체를 쓰는 사진)은 원본 전체를 크롭으로 본다.
- tw · th = 박스(+여유)를 원본 화소 그대로 잘랐을 때의 가로 · 세로(px) — 가변 입력과 묶음(배치) 구성에 쓴다.

  python ml/field_cls/make_bead_boxes.py --manifests ml/field_dataset/manifests_v11_811c \
      --roots C:/data/dataset_v11c_roots/dataset_v7cc C:/data/dataset_v11c_roots/dataset_v8addcc C:/data/dataset_v11c_roots/811c \
      --out C:/data/dataset_v11c_roots/bead_boxes_811c.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import os

MARGIN_PX = 50  # 원본 화소 — prefill_boxes.MARGIN_PX 와 같은 값


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifests", required=True, help="분할 매니페스트 폴더(박스 · 자르기 열이 있는 것)")
    ap.add_argument("--roots", nargs="+", required=True, help="추출본 루트(파일명 · 원본 크기가 있는 <split>_manifest.csv)")
    ap.add_argument("--splits", nargs="+", default=["train", "val", "test"])
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    info = {}  # (package, id) -> (추출본 파일명, 원본 W, 원본 H)
    for root in args.roots:
        for split in args.splits:
            p = os.path.join(root, "%s_manifest.csv" % split)
            if not os.path.exists(p):
                continue
            with open(p, encoding="utf-8-sig") as f:
                for r in csv.DictReader(f):
                    info[(r["package"], str(r["id"]))] = (r["file"], int(r["orig_w"]), int(r["orig_h"]))

    out_rows, n_multi, n_nocrop, n_low = [], 0, 0, 0
    for split in args.splits:
        with open(os.path.join(args.manifests, "%s_manifest.csv" % split), encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            key = (r["package"], str(r["id"]))
            assert key in info, "추출본 매니페스트에 없는 행: %s" % (key,)
            fname, ow, oh = info[key]
            boxes = json.loads(r["boxes"]) if r["boxes"].strip() else []
            assert boxes, "박스 없는 행: %s" % (key,)
            if r["crop"].strip():
                cx, cy, cw, ch = json.loads(r["crop"])[:4]
            else:
                cx, cy, cw, ch = 0.0, 0.0, 1.0, 1.0
                n_nocrop += 1
            n_multi += len(boxes) > 1
            best = None
            for b in boxes:
                x, y, w, h = b[:4]
                ix = max(0.0, min(x + w, cx + cw) - max(x, cx))
                iy = max(0.0, min(y + h, cy + ch) - max(y, cy))
                if best is None or ix * iy > best[0]:
                    best = (ix * iy, x, y, w, h)
            inter, x, y, w, h = best
            n_low += inter < 0.9 * w * h  # 박스의 10% 넘게 크롭 밖 — 수가 많으면 확인할 것
            # 원본 화소에서 여유를 더한 뒤 크롭 경계로 자른다
            x0 = max(x * ow - MARGIN_PX, cx * ow)
            y0 = max(y * oh - MARGIN_PX, cy * oh)
            x1 = min((x + w) * ow + MARGIN_PX, (cx + cw) * ow)
            y1 = min((y + h) * oh + MARGIN_PX, (cy + ch) * oh)
            assert x1 > x0 and y1 > y0, "크롭과 겹치지 않는 박스: %s" % (key,)
            out_rows.append({
                "file": fname, "split": split,
                "x0": round((x0 - cx * ow) / (cw * ow), 5), "y0": round((y0 - cy * oh) / (ch * oh), 5),
                "x1": round((x1 - cx * ow) / (cw * ow), 5), "y1": round((y1 - cy * oh) / (ch * oh), 5),
                "tw": int(round(x1 - x0)), "th": int(round(y1 - y0)),
            })
    names = [r["file"] for r in out_rows]
    assert len(names) == len(set(names)), "추출본 파일명이 겹친다"
    with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "split", "x0", "y0", "x1", "y1", "tw", "th"])
        w.writeheader()
        w.writerows(out_rows)
    print("%s — %d행 (박스 2개 이상 %d · 자르기 없음 %d · 박스의 10%% 넘게 크롭 밖 %d)" % (
        args.out, len(out_rows), n_multi, n_nocrop, n_low))


if __name__ == "__main__":
    main()
