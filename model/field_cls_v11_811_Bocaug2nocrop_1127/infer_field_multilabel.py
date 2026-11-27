# -*- coding: utf-8 -*-
"""현장 비드 분류 11-27 기준 모델(데이터셋 811 · 과볼록 변형본 ×2 · 학습 자르기 끔 · 트랙 B 멀티라벨 · yolo26s-cls · 1493×1120 · 시드 42) 추론 예시
(11/13 묶음 release/v11_811_Boc6_1113 의 스크립트와 같다 — 입력·출력 해석이 같아 기본 가중치 경로만 바꿨다).

학습 때 모델이 본 입력은 "EXIF 회전을 반영한 원본 사진 → 라벨러식 4:3 크롭(원본 해상도) → 1493×1120 으로
BILINEAR 리사이즈(4:3 그대로, 왜곡 없음)" 한 직사각 이미지다 — 입력은 rectS1120_1103 묶음과 같다.
달라진 것은 출력이다. 이 모델은 클래스마다 시그모이드 + BCE 로 학습한 멀티라벨 모델이라
**소프트맥스 출력(out[0])을 쓰면 안 되고 로짓(out[1])에 시그모이드를 씌워야 한다** — 5개 점수는 서로 독립이고
합이 1 이 아니다. ultralytics predict() 는 정사각 전제(CenterCrop)에 소프트맥스라 이 모델에는 쓸 수 없다.
반드시 이 스크립트의 classify()(eval_field_cls.py --rect 1493 1120 --multilabel 과 동일 경로)를 쓴다.

사용법:
  python infer_field_multilabel.py 사진.jpg                        # 원본 사진 → BB 검출 → 4:3 크롭 → 1493×1120 → 분류
  python infer_field_multilabel.py 사진.jpg --crop 0.21 0.30 0.58 0.44   # 크롭 박스 [x,y,w,h](0~1 비율)를 직접 줄 때 (BB 생략)
  python infer_field_multilabel.py 크롭.jpg --cropped               # 이미 4:3 크롭된 이미지(dataset_vN 규격)일 때
  옵션: --cls <분류 가중치> --bb <BB 가중치> --device cpu|0 --k 0.5 (결함 점수 임계값; 없으면 최고 점수 클래스)

출력(JSON 한 줄): 판정·클래스(영문/한글)·결함 점수(결함 4종 점수의 최댓값)·5클래스 점수·사용한 크롭 박스.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
CLS_WEIGHTS = os.path.join(HERE, "field_cls_v11_811_Bocaug2nocrop_26s_1120rectS_s42_1127.pt")  # 11-27 묶음 — 11/13 묶음 스크립트 그대로, 기본 가중치만 이 폴더 것
# BB v9 는 깃에 있다(ml/field_bbox/weights/). 묶음만 따로 받아 쓰면 스크립트와 같은 폴더에 둔다.
BB_NAME = "v9_11n_s480_e30_seed2026_last.pt"
BB_WEIGHTS = next(
    (p for p in (os.path.join(HERE, BB_NAME),
                 os.path.join(HERE, "..", "..", "..", "field_bbox", "weights", BB_NAME))
     if os.path.exists(p)),
    os.path.join(HERE, BB_NAME))
RECT_W, RECT_H = 1493, 1120  # 학습 입력(rectS 1120 = 4/3·1120 × 1120) — 고정
BB_IMGSZ = 480               # BB 채택본 규칙 — 고정 (ml/field_bbox/RESULTS.md)
MARGIN_PX, BETA = 50, -0.02  # 크롭 편측 여백(원본 px) · 세로 오프셋 (ml/field_dataset/prefill_boxes.py 와 동일, 11/4~)
GOOD = "good"
CLASS_TO_LABEL = {
    "good": "정상", "porosity": "기공", "crack": "크레이터 크랙", "burnthrough": "용락", "overconvex": "과볼록",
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


def derive_crop_n(box_xyxyn, W, H, beta=BETA):
    """예측 박스(정규화 xyxy) → 라벨러식 4:3 크롭 [x,y,w,h] 0~1 (prefill_boxes.derive_crop_n 그대로)."""
    bx, by = box_xyxyn[0], box_xyxyn[1]
    bw, bh = box_xyxyn[2] - box_xyxyn[0], box_xyxyn[3] - box_xyxyn[1]
    cw = min(bw + 2 * MARGIN_PX / W, 1.0)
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


def classify(cls_model, crop_im, device, k=None):
    """4:3 크롭 → Resize(1120, 1493) → ToTensor → forward → 로짓에 시그모이드
    — eval_field_cls.py --rect 1493 1120 --multilabel 과 동일 경로.
    모델 출력은 (softmax 확률, logits) 튜플이다. BCE 로 학습한 모델이라 softmax 쪽은 버리고 logits 를 쓴다."""
    import torch
    import torchvision.transforms as T

    tf = T.Compose([T.Resize((RECT_H, RECT_W)), T.ToTensor()])
    dev = torch.device("cuda:%s" % device if device != "cpu" else "cpu")
    net = cls_model.model.eval().to(dev)
    names = cls_model.names
    with torch.no_grad():
        out = net(tf(crop_im).unsqueeze(0).to(dev))
    assert isinstance(out, (list, tuple)) and len(out) >= 2, \
        "(probs, logits) 튜플 출력 전제 — ultralytics 버전의 분류 헤드 출력 형식 확인 필요"
    p = torch.sigmoid(out[1])[0].cpu().tolist()
    probs = {names[j]: float(p[j]) for j in range(len(p))}
    score = max(v for c, v in probs.items() if c != GOOD)  # 결함 점수 = 결함 4종 점수의 최댓값
    top = max(probs, key=probs.get)                        # 최고 점수 클래스
    if k is None:
        decision_cls = top
    else:                                                  # 임계값 운용: 결함 점수 ≥ k 면 결함, 종류는 결함 중 1등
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
    ap.add_argument("--k", type=float, default=None, help="결함 점수 임계값 (없으면 최고 점수 클래스)")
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
