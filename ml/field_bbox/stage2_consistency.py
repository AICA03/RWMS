# -*- coding: utf-8 -*-
"""2단계 — 분류 연결 시험: 모델 박스 파생 크롭이 라벨러 크롭과 같은 판정을 내는가.

박스 모델 후보(1단계 상위 3: 480/640/960)마다:
  bbox_v2 val 원본(무크롭) → 검출 → 중앙 우선 top-1 박스 → 크롭 파생 → 채택 분류 모델(f4)
라벨러 크롭(dataset_v2 val)을 같은 분류기에 넣은 판정과 비교한다.

크롭 파생 규칙 — 학습셋 라벨러 자르기의 실측 분포(중앙값)를 실행 시점에 다시 재서 쓴다
(하드코딩 없음 — 데이터가 추가되면 분포도 갱신된다):
  폭 = α·박스폭 (α=cw/bw 중앙값) · 가로 중앙 정렬 · 세로 중심 = 박스 중심 + β·박스높이
  (β=오프셋 중앙값) · 화면비 4:3(픽셀) 고정 · 화면 경계는 밀어넣은 뒤 클램프

판정 규격은 채택 묶음 predict.py 계약 그대로: 11클래스 → 결함 9종 환산, 임계값 0.80.
"""
from __future__ import annotations
import argparse
import csv
import json
import os
import sys

import numpy as np
from PIL import Image, ImageOps
from ultralytics import YOLO

BUNDLE = r"C:\workspace\FP-output\outputs\candidate_v11x_0929"
ROOT = r"C:\data\field_20261015"
REPO_DS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "field_dataset")
SRC_DIR = {
    "labeling_iphone13pro_sungwoo": os.path.join(ROOT, "아이폰13pro_성우"),
    "labeling_dslr_dahye": os.path.join(ROOT, "DSLR_김다혜"),
    "labeling_iphone13_somin": os.path.join(ROOT, "아이폰13_소민"),
}
sys.path.insert(0, BUNDLE)
from predict import LABELS, THRESHOLD, load, probs_of, to_defect_scores  # noqa: E402


def margin_rule():
    """학습셋에서 라벨러 자르기↔비드 박스 관계의 중앙값을 잰다."""
    info = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig")):
        if r["boxes"] and r["boxes"] != "[]" and r["crop"]:
            info[(r["package"], int(r["id"]))] = (json.loads(r["boxes"])[0], json.loads(r["crop"]))
    alphas, betas = [], []
    for r in csv.DictReader(open(os.path.join(REPO_DS, "train_manifest.csv"), encoding="utf-8-sig")):
        k = (r["package"], int(r["id"]))
        if k not in info:
            continue
        (bx, by, bw, bh), (cx, cy, cw, ch) = info[k]
        alphas.append(cw / bw)
        betas.append(((cy + ch / 2) - (by + bh / 2)) / bh)
    return float(np.median(alphas)), float(np.median(betas))


def derive_crop(box, W, H, alpha, beta):
    """예측 박스(정규화 xyxy) → 라벨러식 4:3 크롭(픽셀 박스)."""
    bx, by, bw, bh = box[0], box[1], box[2] - box[0], box[3] - box[1]
    cw = min(alpha * bw, 1.0)
    ch = min((cw * W) * 3 / 4 / H, 1.0)
    ccx = bx + bw / 2
    ccy = by + bh / 2 + beta * bh
    x0 = min(max(ccx - cw / 2, 0.0), 1.0 - cw)
    y0 = min(max(ccy - ch / 2, 0.0), 1.0 - ch)
    return (round(x0 * W), round(y0 * H), round((x0 + cw) * W), round((y0 + ch) * H))


def judge(scores):
    hits = frozenset(lab for lab, s in scores.items() if s >= THRESHOLD)
    return ("결함" if hits else "정상"), hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", default="480,640,960")
    ap.add_argument("--work", default=os.path.join(ROOT, "stage2_crops"))
    ap.add_argument("--scores-out", default="")
    args = ap.parse_args()

    alpha, beta = margin_rule()
    print("크롭 파생 규칙(학습셋 중앙값): 폭 x%.3f · 세로 오프셋 %+.3fbh" % (alpha, beta))

    val = list(csv.DictReader(open(os.path.join(REPO_DS, "val_manifest.csv"), encoding="utf-8-sig")))
    cls_model, names = load(os.path.join(BUNDLE, "img_cls_v11x_0929_f4.pt"))
    score_rows = []

    def classify(path, cond, fname, gt):
        s = to_defect_scores(probs_of(cls_model, path), names)
        row = {"file": fname, "cond": cond, "gt": gt}
        row.update({k: round(v, 4) for k, v in s.items()})
        score_rows.append(row)
        return judge(s)

    def crop_and_judge(box_xyxyn, r, crop_dir, cond):
        im = ImageOps.exif_transpose(Image.open(
            os.path.join(SRC_DIR[r["package"]], r["orig_file"]))).convert("RGB")
        crop = im.crop(derive_crop(box_xyxyn, im.size[0], im.size[1], alpha, beta))
        cp = os.path.join(crop_dir, r["file"])
        crop.save(cp, quality=95)
        return classify(cp, cond, r["file"], r["label"])

    def gt_box(fname):
        vals = open(os.path.join(ROOT, "bbox_v2", "labels", "val",
                                 os.path.splitext(fname)[0] + ".txt")).read().split()
        xc, yc, w, h = map(float, vals[1:5])
        return (xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2)

    print("기준 판정: 라벨러 크롭 70장 (dataset_v2/val)")
    ref = {}
    for r in val:
        ref[r["file"]] = classify(os.path.join(ROOT, "dataset_v2", "val", "images", r["file"]),
                                  "labeler", r["file"], r["label"])

    # 통제 조건 — 정답 비드 박스에 같은 파생 규칙: 박스 예측 오차 없이 '규칙+분류기 민감성'만 측정
    conds = [("gtbox", None)] + [("s_%d" % int(s), int(s)) for s in args.sizes.split(",")]
    for cond, S in conds:
        det = None if S is None else YOLO(os.path.join(ROOT, "bbox_weights", "s_%d_last.pt" % S))
        crop_dir = os.path.join(args.work, cond)
        os.makedirs(crop_dir, exist_ok=True)
        agree_bin = agree_cls = 0
        diffs = []
        for r in val:
            if S is None:
                box = gt_box(r["file"])
            else:
                rr = det.predict(os.path.join(ROOT, "bbox_v2", "images", "val", r["file"]),
                                 imgsz=S, conf=0.01, verbose=False)[0]
                boxes = rr.boxes.xyxyn.tolist()
                k = min(range(len(boxes)), key=lambda i: ((boxes[i][0] + boxes[i][2]) / 2 - 0.5) ** 2
                        + ((boxes[i][1] + boxes[i][3]) / 2 - 0.5) ** 2)
                box = boxes[k]
            j = crop_and_judge(box, r, crop_dir, cond)
            b_ref, c_ref = ref[r["file"]]
            agree_bin += int(j[0] == b_ref)
            agree_cls += int(j[1] == c_ref)
            if j[0] != b_ref or j[1] != c_ref:
                diffs.append("%s: 라벨러=%s%s 모델=%s%s" % (
                    r["file"], b_ref, sorted(c_ref), j[0], sorted(j[1])))
        n = len(val)
        print("%s: 이항 일치 %d/%d · 검출 클래스 집합 일치 %d/%d" % (cond, agree_bin, n, agree_cls, n))
        for d in diffs:
            print("   불일치 —", d)

    if args.scores_out:
        cols = ["file", "cond", "gt"] + LABELS
        with open(args.scores_out, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(score_rows)


if __name__ == "__main__":
    main()
