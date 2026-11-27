"""3단계 축 3 — 위치 채점 (검출 A · 세그 B).

train_det.py 가 남긴 예측 원본(conf 0.01)만 읽는다. 재추론도 재학습도 없다.
그래서 임계값을 바꿔가며 몇 번이든 다시 잴 수 있다.

채점 방식은 원본 `detect_seg/code/det_pr_map.py` 와 같다 —
신뢰도 높은 예측부터 정답에 1:1 그리디 매칭하고 IoU 0.3 을 넘으면 맞은 것으로 센다.
세그도 같은 정답(사람이 친 박스)으로 잰다. 마스크의 외접 박스가 아니라
ultralytics 가 함께 내는 박스를 쓴다 — 원본과 같다.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

IOU_THR = 0.3
SWEEP = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    x1 = np.maximum(a[:, None, 0], b[None, :, 0]); y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2]); y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    aa = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    bb = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (aa[:, None] + bb[None, :] - inter + 1e-9)


def gt_boxes(label_path: Path, w: int, h: int) -> np.ndarray:
    out = []
    if label_path.exists():
        for line in label_path.read_text(encoding="utf-8").splitlines():
            t = line.split()
            if len(t) >= 5:
                cx, cy, bw, bh = (float(v) for v in t[1:5])
                out.append([(cx - bw / 2) * w, (cy - bh / 2) * h,
                            (cx + bw / 2) * w, (cy + bh / 2) * h])
    return np.array(out) if out else np.zeros((0, 4))


def match(pred: np.ndarray, conf: np.ndarray, gt: np.ndarray, thr: float) -> tuple[int, int, int]:
    """신뢰도 내림차순 1:1 그리디 매칭. 반환 (맞은 정답 수, 헛박스 수, 예측 수)."""
    keep = conf >= thr
    pred, conf = pred[keep], conf[keep]
    if len(pred) == 0:
        return 0, 0, 0
    order = np.argsort(-conf)
    pred = pred[order]
    if len(gt) == 0:
        return 0, len(pred), len(pred)
    ious = iou_matrix(pred, gt)
    used, tp = set(), 0
    for i in range(len(pred)):
        best, best_j = 0.0, -1
        for j in range(len(gt)):
            if j in used:
                continue
            if ious[i, j] > best:
                best, best_j = ious[i, j], j
        if best >= IOU_THR:
            used.add(best_j); tp += 1
    return tp, len(pred) - tp, len(pred)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--predictions", type=Path, required=True, help="예측 원본 폴더")
    p.add_argument("--boxing-root", type=Path, required=True)
    p.add_argument("--mode", required=True,
                   help="예측 파일 접두사 (box · seg · mb-multi 등)")
    p.add_argument("--label-dir", help="정답 라벨 폴더 이름 (기본 labels)")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    # 채점은 사람이 친 박스로 한다. 다중박스 실험은 그 조건의 라벨을 정답으로 쓴다.
    label_dir = args.boxing_root / (args.label_dir or "labels") / "train"
    rows = []
    for f in sorted(args.predictions.glob(f"{args.mode}_fold*.json")):
        rows.extend(json.loads(f.read_text(encoding="utf-8")))
    if not rows:
        raise SystemExit(f"예측 원본이 없다: {args.predictions}/{args.mode}_fold*.json")
    print(f"[{args.mode}] 예측 {len(rows)}장 · 조각 {len(set(r['fold'] for r in rows))}개")

    result = {"mode": args.mode, "n_images": len(rows), "iou_threshold": IOU_THR, "sweep": {}}
    per_fold_recall = defaultdict(lambda: defaultdict(lambda: [0, 0]))

    for thr in SWEEP:
        tp = fp = n_gt = n_pred = 0
        good_with_box = n_good = 0
        per_class = defaultdict(lambda: [0, 0, 0])      # tp, n_gt, fp
        for r in rows:
            stem = Path(r["image"]).stem
            cls = stem.split("__")[0]
            gt = gt_boxes(label_dir / f"{stem}.txt", r["width"], r["height"])
            pred = np.array(r["boxes"]) if r["boxes"] else np.zeros((0, 4))
            conf = np.array(r["conf"]) if r["conf"] else np.zeros((0,))
            t, f_, n = match(pred, conf, gt, thr)
            tp += t; fp += f_; n_gt += len(gt); n_pred += n
            per_class[cls][0] += t; per_class[cls][1] += len(gt); per_class[cls][2] += f_
            if len(gt) == 0:
                n_good += 1
                good_with_box += int(n > 0)
            fr = per_fold_recall[thr][r["fold"]]
            fr[0] += t; fr[1] += len(gt)
        recall = tp / n_gt if n_gt else 0.0
        precision = tp / n_pred if n_pred else 0.0
        f1 = 2 * recall * precision / (recall + precision) if (recall + precision) else 0.0
        result["sweep"][f"{thr:.2f}"] = {
            "recall": round(recall, 4), "precision": round(precision, 4), "f1": round(f1, 4),
            "tp": tp, "fp": fp, "n_gt": n_gt, "n_pred": n_pred,
            "fp_per_image": round(fp / len(rows), 4),
            "good_with_box": good_with_box, "n_good": n_good,
            "good_fp_rate": round(good_with_box / n_good, 4) if n_good else None,
            "per_fold_recall": {str(k): round(v[0] / v[1], 4) if v[1] else None
                                for k, v in sorted(per_fold_recall[thr].items())},
            "per_class": {c: {"recall": round(v[0] / v[1], 4) if v[1] else None,
                              "n_gt": v[1], "fp": v[2],
                              "fp_per_image": round(v[2] / max(1, sum(
                                  1 for r in rows if Path(r["image"]).stem.split("__")[0] == c)), 4)}
                          for c, v in sorted(per_class.items())},
        }

    # 조각 간 표준편차 — 재현율의 흔들림
    for thr, d in result["sweep"].items():
        vals = [v for v in d["per_fold_recall"].values() if v is not None]
        d["recall_fold_std"] = round(float(np.std(vals)), 4) if vals else None

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n{'conf':>6} {'재현율':>8} {'정밀도':>8} {'F1':>8} {'장당오탐':>9} {'정상오탐':>9} {'조각std':>8}")
    for thr in SWEEP:
        d = result["sweep"][f"{thr:.2f}"]
        print(f"{thr:>6.2f} {d['recall']:>8.4f} {d['precision']:>8.4f} {d['f1']:>8.4f} "
              f"{d['fp_per_image']:>9.3f} {str(d['good_fp_rate']):>9} {str(d['recall_fold_std']):>8}")
    print(f"\n저장: {args.out}")


if __name__ == "__main__":
    main()
