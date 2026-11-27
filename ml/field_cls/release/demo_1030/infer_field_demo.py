# -*- coding: utf-8 -*-
"""현장 비드 분류 시연 모델(v2345 · yolo11n-cls · 800 · str · 시드 2026) 추론 예시 — 학습과 같은 전처리 체인.

학습 때 모델이 본 입력은 "EXIF 회전을 반영한 원본 사진 → 라벨러식 4:3 크롭(원본 해상도) → 800×800 으로
왜곡 리사이즈(BILINEAR)" 한 정사각 이미지다. .pt 에는 이 전처리가 남지 않으므로 아래 체인을 그대로 써야
같은 모델이 된다. 정사각이 아닌 이미지를 바로 predict 에 넣으면 ultralytics 기본 CenterCrop 이 양옆을 잘라
다른 결과가 나온다(Intel 라인 실측 71.7% 뒤집힘).

사용법:
  python infer_field_demo.py 사진.jpg                        # 원본 사진 → BB 검출 → 4:3 크롭 → 800² 왜곡 → 분류
  python infer_field_demo.py 사진.jpg --crop 0.21 0.30 0.58 0.44   # 크롭 박스 [x,y,w,h](0~1 비율)를 직접 줄 때 (BB 생략)
  python infer_field_demo.py 크롭.jpg --cropped               # 이미 4:3 크롭된 이미지(dataset_vN 규격)일 때
  옵션: --cls <분류 가중치> --bb <BB 가중치> --device cpu|0 --k 0.7 (결함 점수 임계값; 없으면 argmax)

출력(JSON 한 줄): 판정·클래스(영문/한글)·결함 점수(1−P(정상))·8클래스 확률·사용한 크롭 박스.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
CLS_WEIGHTS = os.path.join(HERE, "field_cls_v2345_11n_800str_s2026_1030.pt")
BB_WEIGHTS = os.path.join(HERE, "v4_s480_e30_seed2026_last.pt")
IMGSZ = 800          # 학습 해상도 — 고정
BB_IMGSZ = 480       # BB 채택본 규칙 — 고정 (bbox_weights/README_사용계약.md)
ALPHA, BETA = 1.047, -0.02   # 크롭 폭 배수 · 세로 오프셋 (ml/field_dataset/prefill_boxes.py 와 동일)
GOOD = "good"
CLASS_TO_LABEL = {
    "good": "정상", "porosity": "기공", "crack": "크레이터 크랙", "burnthrough": "용락",
    "overconvex": "과볼록", "missing": "작업 누락", "offweld": "편용접", "overlap": "오버랩",
}


def load_photo(path):
    """EXIF 회전을 픽셀에 반영한 RGB 이미지 — 라벨링 패키지 large/ 및 dataset_vN 과 같은 좌표계."""
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def select_bead_box(bb_model, im, device):
    """BB 채택본 규칙: conf 0.01 전체 풀에서 이미지 중심에 가장 가까운 박스 1개 (정규화 xyxy)."""
    r = bb_model.predict(im, imgsz=BB_IMGSZ, conf=0.01, device=device, verbose=False)[0]
    pool = list(zip(r.boxes.xyxyn.tolist(), r.boxes.conf.tolist()))
    if not pool:
        return None, None
    k = min(range(len(pool)),
            key=lambda i: ((pool[i][0][0] + pool[i][0][2]) / 2 - 0.5) ** 2
            + ((pool[i][0][1] + pool[i][0][3]) / 2 - 0.5) ** 2)
    return pool[k]


def derive_crop_n(box_xyxyn, W, H, alpha=ALPHA, beta=BETA):
    """예측 박스(정규화 xyxy) → 라벨러식 4:3 크롭 [x,y,w,h] 0~1 (prefill_boxes.derive_crop_n 그대로)."""
    bx, by = box_xyxyn[0], box_xyxyn[1]
    bw, bh = box_xyxyn[2] - box_xyxyn[0], box_xyxyn[3] - box_xyxyn[1]
    cw = min(alpha * bw, 1.0)
    ch = min((cw * W) * 3 / 4 / H, 1.0)
    ccx = bx + bw / 2
    ccy = by + bh / 2 + beta * bh
    x0 = min(max(ccx - cw / 2, 0.0), 1.0 - cw)
    y0 = min(max(ccy - ch / 2, 0.0), 1.0 - ch)
    return [round(x0, 4), round(y0, 4), round(cw, 4), round(ch, 4)]


def crop_image(im, crop_n):
    """dataset_vN 생성기와 같은 픽셀 경계: round(비율 × 원본 크기)."""
    W, H = im.size
    x, y, w, h = crop_n
    return im.crop((round(x * W), round(y * H), round((x + w) * W), round((y + h) * H)))


def stretch_square(im, side=IMGSZ):
    """4:3 크롭 → 정사각 왜곡 리사이즈 (make_stretch_copies.stretch_square 와 같은 BILINEAR)."""
    return im.resize((side, side), Image.BILINEAR)


def classify(cls_model, crop_im, device, k=None):
    sq = stretch_square(crop_im)
    res = cls_model.predict(sq, imgsz=IMGSZ, device=device, verbose=False)[0]
    probs = {res.names[j]: float(p) for j, p in enumerate(res.probs.data.tolist())}
    score = 1.0 - probs[GOOD]
    top = max(probs, key=probs.get)                       # argmax
    if k is None:
        decision_cls = top
    else:                                                 # 임계값 운용: 결함 점수 ≥ k 면 결함, 종류는 결함 중 1등
        decision_cls = max((c for c in probs if c != GOOD), key=probs.get) if score >= k else GOOD
    return {
        "judgement": "정상" if decision_cls == GOOD else "결함",
        "class": decision_cls, "label": CLASS_TO_LABEL[decision_cls],
        "defect_score": round(score, 4), "rule": "argmax" if k is None else "k=%.2f" % k,
        "argmax_class": top,
        "probs": {c: round(p, 4) for c, p in sorted(probs.items(), key=lambda kv: -kv[1])},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--crop", type=float, nargs=4, metavar=("X", "Y", "W", "H"), help="크롭 박스 0~1 비율 (BB 생략)")
    ap.add_argument("--cropped", action="store_true", help="입력이 이미 4:3 크롭본")
    ap.add_argument("--cls", default=CLS_WEIGHTS)
    ap.add_argument("--bb", default=BB_WEIGHTS)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--k", type=float, default=None, help="결함 점수 임계값 (없으면 argmax)")
    args = ap.parse_args()

    from ultralytics import YOLO

    im = load_photo(args.image)
    out = {"image": os.path.basename(args.image), "size": list(im.size)}
    if args.cropped:
        crop_im, out["crop"] = im, None
    else:
        if args.crop:
            crop_n = [round(v, 4) for v in args.crop]
            out["bb_box"] = None
        else:
            box, conf = select_bead_box(YOLO(args.bb), im, args.device)
            if box is None:
                print(json.dumps({**out, "error": "BB 무검출 — 박스를 직접 그려 --crop 으로 주세요"}, ensure_ascii=False))
                sys.exit(2)
            out["bb_box"] = {"xyxyn": [round(v, 4) for v in box], "conf": round(conf, 4)}
            crop_n = derive_crop_n(box, *im.size)
        out["crop"] = crop_n
        crop_im = crop_image(im, crop_n)
    out.update(classify(YOLO(args.cls), crop_im, args.device, args.k))
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
