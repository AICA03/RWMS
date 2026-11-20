# -*- coding: utf-8 -*-
"""현장 분류 평가 하네스 — 미검/과검 · 클래스별 F1 · 부품 단위 · 임계값 스윕.

사용법 (파드):
  python3 eval_field_cls.py --weights runs_cls/v2_11n_224_s42/weights/last.pt \
      --src /data/field_cls/dataset_v2 --imgsz 224 \
      --out runs_cls/v2_11n_224_s42/metrics.json --preds runs_cls/v2_11n_224_s42/preds.csv

- 판정 규칙: 결함 점수 = 1 - P(good). 임계값 스윕과 별도로 argmax 판정도 기록한다.
- 부품 단위: 매니페스트 part_no 가 있는 행만 묶는다 (v2 train 은 part_no 없음 — val 만 있음).
- --src 를 여러 개 주면 각 루트의 val 매니페스트를 합쳐 평가한다 (v2+v3).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from field_labels import GOOD, LABEL_TO_CLASS  # noqa: E402

THRESHOLDS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]


def load_rows(src_roots, split):
    rows = []
    for root in src_roots:
        with open(os.path.join(root, "%s_manifest.csv" % split), encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                r["_path"] = os.path.join(root, split, "images", r["file"])
                rows.append(r)
    return rows


def f1(tp, fp, fn):
    denom = 2 * tp + fp + fn
    return (2 * tp / denom) if denom else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--src", nargs="+", required=True, help="dataset_vN 루트 (복수면 병합 평가)")
    ap.add_argument("--split", default="val")
    ap.add_argument("--imgsz", type=int, default=224)
    ap.add_argument("--device", default="0")
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--rect", type=int, nargs=2, metavar=("W", "H"),
                    help="직사각 평가 (예: --rect 1067 800) — predict 대신 수동 전처리 경로")
    ap.add_argument("--multilabel", action="store_true",
                    help="트랙 B(BCE 학습) 평가: logits→시그모이드, 결함 점수 = 결함 헤드 max. --rect 필수")
    ap.add_argument("--bead-boxes", default="", help="비드 박스 표(make_bead_boxes.py) — --box-mode 와 함께 쓴다 (11/18 구조 비교)")
    ap.add_argument("--box-mode", choices=["mask", "tight"], default="",
                    help="학습과 같은 비드 박스 입력(bead_view.py): mask=박스 밖 검정 · tight=박스만 잘라 한 장씩. --rect 필수")
    ap.add_argument("--max-pixels", type=int, default=0, help="tight 에서 이보다 큰 사진만 줄인다 — 학습과 같은 값")
    ap.add_argument("--fit-box", type=int, nargs=2, metavar=("W", "H"), default=None,
                    help="tight 에서 가로·세로가 W×H 안에 들어가게만 줄인다 — 학습과 같은 값 (11/20)")
    ap.add_argument("--exclude", nargs="*", default=[],
                    help="평가에서 제외할 라벨(한글) — 예: --exclude '작업 누락' 편용접")
    ap.add_argument("--out", required=True, help="metrics.json 경로")
    ap.add_argument("--preds", default="", help="예측 CSV 경로 (선택)")
    args = ap.parse_args()

    from ultralytics import YOLO

    rows = load_rows(args.src, args.split)
    excl = {e.strip() for e in args.exclude}
    n_excluded = sum(1 for r in rows if r["label"].strip() in excl)
    rows = [r for r in rows if r["label"].strip() not in excl]
    unmapped = [r for r in rows if r["label"].strip() not in LABEL_TO_CLASS]
    rows = [r for r in rows if r["label"].strip() in LABEL_TO_CLASS]

    model = YOLO(args.weights)
    preds = []  # (row, prob_dict)
    if args.rect:
        # 직사각 경로: 학습(--rect)과 같은 전처리 — cv2 로드(EXIF 적용, ultralytics 와 동일)
        # → RGB → Resize((H,W)) → ToTensor. 정규화는 identity(8.4.138 실측)라 생략.
        # 모델 출력은 (softmax 확률, logits) 튜플 — 확률 합 1.0 실측.
        import cv2
        import torch
        import torchvision.transforms as T
        from PIL import Image

        w_in, h_in = args.rect
        tf = T.Compose([T.Resize((h_in, w_in)), T.ToTensor()])
        view = None
        if args.box_mode:  # 학습(train_field_struct.py)과 같은 함수로 입력을 만든다
            from bead_view import base_name, bead_view, load_boxes
            boxes = load_boxes(args.bead_boxes)

            def view(pil, name):
                return bead_view(pil, boxes[base_name(name)], args.box_mode, args.max_pixels, args.fit_box)
            if args.box_mode == "tight":  # 사진마다 크기가 달라 줄이지 않고 한 장씩 넣는다
                tf = T.ToTensor()
                args.batch = 1
        dev = torch.device("cuda:%s" % args.device if args.device != "cpu" else "cpu")
        net = model.model.eval().to(dev)
        names = model.names
        with torch.no_grad():
            for i in range(0, len(rows), args.batch):
                chunk = rows[i:i + args.batch]
                ims = []
                for r in chunk:
                    im = cv2.imread(r["_path"])
                    if im is None:
                        raise FileNotFoundError(r["_path"])
                    pil = Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
                    ims.append(tf(view(pil, r["file"]) if view else pil))
                raw = net(torch.stack(ims).to(dev))
                if args.multilabel:
                    # BCE 학습 모델: softmax 가 아니라 logits(튜플 2번째, 8.4.138 실측)에 시그모이드
                    assert isinstance(raw, (list, tuple)) and len(raw) >= 2, \
                        "multilabel 평가는 (probs, logits) 튜플 출력 전제 — 모델 출력 형식 확인 필요"
                    out = torch.sigmoid(raw[1])
                else:
                    out = raw[0] if isinstance(raw, (list, tuple)) else raw
                for r, p in zip(chunk, out.cpu().tolist()):
                    preds.append((r, {names[j]: p[j] for j in range(len(p))}))
    else:
        assert not args.multilabel, "--multilabel 은 --rect 수동 경로에서만 지원"
        assert not args.box_mode, "--box-mode 는 --rect 수동 경로에서만 지원"
        for i in range(0, len(rows), args.batch):
            chunk = rows[i:i + args.batch]
            results = model.predict([r["_path"] for r in chunk], imgsz=args.imgsz,
                                    device=args.device, verbose=False)
            for r, res in zip(chunk, results):
                probs = res.probs.data.tolist()
                names = res.names  # {idx: class}
                preds.append((r, {names[j]: probs[j] for j in range(len(probs))}))

    classes = sorted(preds[0][1].keys()) if preds else []

    def dscore(p):
        # 결함 점수: softmax = 1 - P(good) · multilabel = 결함 헤드 시그모이드 max
        if args.multilabel:
            return max((v for k, v in p.items() if k != GOOD), default=0.0)
        return 1.0 - p.get(GOOD, 0.0)

    # 임계값 스윕
    sweep = {}
    for t in THRESHOLDS:
        fn = fp = 0
        for r, p in preds:
            gt_defect = r["label"].strip() != "정상"
            pred_defect = dscore(p) >= t
            if gt_defect and not pred_defect:
                fn += 1
            if (not gt_defect) and pred_defect:
                fp += 1
        sweep["%.2f" % t] = {"miss": fn, "over": fp}

    # argmax 판정 — 이항 + 클래스별
    n_good = sum(1 for r, _ in preds if r["label"].strip() == "정상")
    n_defect = len(preds) - n_good
    bin_fn = bin_fp = 0
    cls_tp, cls_fp, cls_fn = {}, {}, {}
    correct = 0
    for r, p in preds:
        gt = LABEL_TO_CLASS[r["label"].strip()]
        top = max(p, key=p.get)
        if top == gt:
            correct += 1
        if gt != GOOD and top == GOOD:
            bin_fn += 1
        if gt == GOOD and top != GOOD:
            bin_fp += 1
        if top == gt and gt != GOOD:
            cls_tp[gt] = cls_tp.get(gt, 0) + 1
        elif top != gt:
            if gt != GOOD:
                cls_fn[gt] = cls_fn.get(gt, 0) + 1
            if top != GOOD:
                cls_fp[top] = cls_fp.get(top, 0) + 1

    present = sorted({LABEL_TO_CLASS[r["label"].strip()] for r, _ in preds if r["label"].strip() != "정상"})
    per_class = {}
    for c in present:
        tp, fp_, fn_ = cls_tp.get(c, 0), cls_fp.get(c, 0), cls_fn.get(c, 0)
        n_c = sum(1 for r, _ in preds if LABEL_TO_CLASS[r["label"].strip()] == c)
        per_class[c] = {"n": n_c, "tp": tp, "fp": fp_, "fn": fn_, "f1": round(f1(tp, fp_, fn_), 4)}

    # 부품 단위 (part_no 있는 행만, argmax 규칙)
    parts = {}
    for r, p in preds:
        pn = (r.get("part_no") or "").strip()
        if not pn:
            continue
        key = pn
        gt_defect = r["label"].strip() != "정상"
        pred_defect = max(p, key=p.get) != GOOD
        g, d = parts.get(key, (False, False))
        parts[key] = (g or gt_defect, d or pred_defect)
    part_metrics = None
    if parts:
        ptp = sum(1 for g, d in parts.values() if g and d)
        pfn = sum(1 for g, d in parts.values() if g and not d)
        pfp = sum(1 for g, d in parts.values() if not g and d)
        ptn = sum(1 for g, d in parts.values() if not g and not d)
        part_metrics = {"n_parts": len(parts), "tp": ptp, "fn": pfn, "fp": pfp, "tn": ptn,
                        "accuracy": round((ptp + ptn) / len(parts), 4)}

    metrics = {
        "weights": args.weights,
        "mode": "multilabel" if args.multilabel else "softmax",
        **({"box_mode": args.box_mode, "max_pixels": args.max_pixels, "fit_box": args.fit_box} if args.box_mode else {}),
        "split": args.split,
        "n_images": len(preds),
        "n_good": n_good,
        "n_defect": n_defect,
        "n_unmapped_label": len(unmapped),
        "excluded_labels": sorted(excl),
        "n_excluded_rows": n_excluded,
        "argmax": {
            "image_accuracy": round(correct / len(preds), 4) if preds else 0,
            "miss": bin_fn, "over": bin_fp,
            "per_class": per_class,
            "macro_f1_present": round(sum(v["f1"] for v in per_class.values()) / len(per_class), 4)
            if per_class else 0,
        },
        "sweep_defect_score": sweep,
        "per_part": part_metrics,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=1)
    print(json.dumps(metrics["argmax"], ensure_ascii=False))
    print("sweep:", json.dumps(sweep, ensure_ascii=False))

    if args.preds:
        with open(args.preds, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["file", "gt_label", "pred_class", "defect_score"] + classes)
            for r, p in preds:
                top = max(p, key=p.get)
                w.writerow([r["file"], r["label"], top, round(dscore(p), 4)]
                           + [round(p[c], 4) for c in classes])


if __name__ == "__main__":
    main()
