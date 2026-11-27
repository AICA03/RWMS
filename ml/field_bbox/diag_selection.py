# -*- coding: utf-8 -*-
"""실패 꼬리 진단 — 박스 '검출' 문제인가 '선택' 문제인가 (파드 python 3.8 호환).

이미지당 예측 박스 여러 개 중 top-1을 고르는 규칙 4가지를 같은 예측에 대해 비교한다:
  conf   = 신뢰도 최대 (현행)
  oracle = 정답과 IoU 최대 (상한 — 정답 박스가 예측 안에 있기는 한가)
  area   = 면적 최대
  center = 박스 중심이 이미지 중심에 가장 가까움
oracle이 높은데 conf가 낮으면 → 맞는 박스는 찾았고 고르기만 실패 (선택 규칙 문제).
conf 기준 IoU<0.5 실패 사례는 GT(초록)+전체 예측(빨강, top-1 굵게)을 그려 저장한다.
"""
from __future__ import annotations
import argparse
import os

from PIL import Image, ImageDraw
from ultralytics import YOLO


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    un = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / un if un > 0 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--split", default="val")
    ap.add_argument("--imgsz", type=int, required=True)
    ap.add_argument("--fail-dir", default="")
    ap.add_argument("--files", default="", help="평가를 이 목록(파일명 한 줄씩)으로 제한 — fold 보류분 평가용")
    ap.add_argument("--name", default="")
    ap.add_argument("--out", default="", help="규칙별 집계를 CSV 로 append")
    args = ap.parse_args()

    img_dir = os.path.join(args.data_dir, "images", args.split)
    lab_dir = os.path.join(args.data_dir, "labels", args.split)
    if args.fail_dir:
        os.makedirs(args.fail_dir, exist_ok=True)
    model = YOLO(args.weights)

    file_list = sorted(x for x in os.listdir(img_dir) if x.endswith(".jpg"))
    if args.files:
        keep = {ln.strip() for ln in open(args.files) if ln.strip()}
        file_list = [f for f in file_list if f in keep]

    rules = ("conf", "oracle", "area", "center")
    ious = {r: [] for r in rules}
    for f in file_list:
        vals = open(os.path.join(lab_dir, os.path.splitext(f)[0] + ".txt")).read().split()
        xc, yc, w, h = map(float, vals[1:5])
        gt = (xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2)
        r = model.predict(os.path.join(img_dir, f), imgsz=args.imgsz, conf=0.01, verbose=False)[0]
        if len(r.boxes) == 0:
            for k in rules:
                ious[k].append(0.0)
            continue
        boxes = [tuple(b) for b in r.boxes.xyxyn.tolist()]
        confs = r.boxes.conf.tolist()
        per_iou = [iou(gt, b) for b in boxes]
        pick = {
            "conf": max(range(len(boxes)), key=lambda i: confs[i]),
            "oracle": max(range(len(boxes)), key=lambda i: per_iou[i]),
            "area": max(range(len(boxes)), key=lambda i: (boxes[i][2] - boxes[i][0]) * (boxes[i][3] - boxes[i][1])),
            "center": min(range(len(boxes)), key=lambda i: ((boxes[i][0] + boxes[i][2]) / 2 - 0.5) ** 2 + ((boxes[i][1] + boxes[i][3]) / 2 - 0.5) ** 2),
        }
        for k in rules:
            ious[k].append(per_iou[pick[k]])

        if args.fail_dir and per_iou[pick["conf"]] < 0.5:
            im = Image.open(os.path.join(img_dir, f)).convert("RGB")
            d = ImageDraw.Draw(im)
            W, H = im.size
            d.rectangle([gt[0] * W, gt[1] * H, gt[2] * W, gt[3] * H], outline=(0, 220, 0), width=5)
            for i, b in enumerate(boxes):
                wd = 7 if i == pick["conf"] else 2
                d.rectangle([b[0] * W, b[1] * H, b[2] * W, b[3] * H], outline=(255, 0, 0), width=wd)
                d.text((b[0] * W + 3, b[1] * H + 3), "%.2f" % confs[i], fill=(255, 0, 0))
            im.save(os.path.join(args.fail_dir, f), quality=88)

    n = len(ious["conf"])
    out_rows = []
    for k in rules:
        s = sorted(ious[k])
        med = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
        row = {"name": args.name or args.weights, "rule": k, "n": n,
               "mean": round(sum(ious[k]) / n, 4), "median": round(med, 4),
               "ok50": sum(1 for v in ious[k] if v >= 0.5),
               "ok75": sum(1 for v in ious[k] if v >= 0.75)}
        out_rows.append(row)
        print("%s: mean %.4f  median %.4f  ok50 %d/%d  ok75 %d/%d" % (
            k, row["mean"], row["median"], row["ok50"], n, row["ok75"], n))
    if args.out:
        import csv as _csv
        exists = os.path.exists(args.out)
        with open(args.out, "a", newline="") as fp:
            w = _csv.DictWriter(fp, fieldnames=list(out_rows[0].keys()))
            if not exists:
                w.writeheader()
            w.writerows(out_rows)


if __name__ == "__main__":
    main()
