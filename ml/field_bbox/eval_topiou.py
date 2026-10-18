# -*- coding: utf-8 -*-
"""비드 박스 모델 평가 — 이미지당 최고 신뢰도 박스 1개의 IoU (파드 python 3.8 호환).

지표(과제 정의에 맞춤 — 이미지당 비드 1개):
- top-1 IoU 평균·중앙값, 성공률 IoU>=0.5 / >=0.75, 미검출 수(박스 0개), 다중 박스 수
사용: python3 eval_topiou.py --weights W --data-dir D --split val --imgsz 640 --out results.csv
"""
from __future__ import annotations
import argparse
import csv
import os

from ultralytics import YOLO


def iou(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    iy = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = ix * iy
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return inter / union if union > 0 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--split", default="val")
    ap.add_argument("--imgsz", type=int, required=True)
    ap.add_argument("--name", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    img_dir = os.path.join(args.data_dir, "images", args.split)
    lab_dir = os.path.join(args.data_dir, "labels", args.split)
    files = sorted(f for f in os.listdir(img_dir) if f.endswith(".jpg"))

    model = YOLO(args.weights)
    ious, misses, multi = [], [], 0
    for f in files:
        vals = open(os.path.join(lab_dir, os.path.splitext(f)[0] + ".txt")).read().split()
        xc, yc, w, h = map(float, vals[1:5])
        r = model.predict(os.path.join(img_dir, f), imgsz=args.imgsz, conf=0.01,
                          verbose=False)[0]
        gt = (xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2)
        n = len(r.boxes)
        if n == 0:
            misses.append(f)
            ious.append(0.0)
            continue
        if n > 1:
            multi += 1
        k = int(r.boxes.conf.argmax())
        bx = r.boxes.xyxyn[k].tolist()
        ious.append(iou(gt, tuple(bx)))

    ious_s = sorted(ious)
    n = len(ious)
    med = ious_s[n // 2] if n % 2 else (ious_s[n // 2 - 1] + ious_s[n // 2]) / 2
    row = {
        "name": args.name or os.path.basename(os.path.dirname(os.path.dirname(args.weights))),
        "weights": args.weights, "split": args.split, "imgsz": args.imgsz, "n": n,
        "iou_mean": round(sum(ious) / n, 4), "iou_median": round(med, 4),
        "ok50": sum(1 for v in ious if v >= 0.5), "ok75": sum(1 for v in ious if v >= 0.75),
        "miss": len(misses), "multi": multi,
    }
    print(row)
    if misses:
        print("미검출:", misses)
    if args.out:
        exists = os.path.exists(args.out)
        with open(args.out, "a", newline="") as fp:
            w = csv.DictWriter(fp, fieldnames=list(row.keys()))
            if not exists:
                w.writeheader()
            w.writerow(row)


if __name__ == "__main__":
    main()
