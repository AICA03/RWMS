"""3단계 — 보고서에 넣을 검출 이미지를 만든다.

예측 원본(JSON)만 읽는다. 모델을 다시 돌리지 않으므로 빠르고, 보고서에 실린 그림과
표의 숫자가 같은 예측에서 나온다는 것이 보장된다.

무엇을 그리나
  초록 = 사람이 친 정답 박스
  파랑 = 모델 예측 (맞은 것, IoU >= 0.3)
  빨강 = 모델 예측 (헛박스)
  주황 반투명 = 세그 마스크

어떤 장을 고르나 (원본 보고서가 실은 것과 같은 종류)
  miss      정답이 있는데 못 맞힌 장 — 무엇을 놓치는지
  falsepos  정상 판재인데 박스를 친 장 — 무엇을 잘못 보는지
  hit       잘 맞힌 장 — 정상 동작 예시
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_axis3 import gt_boxes, iou_matrix  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

GREEN, BLUE, RED = (60, 255, 60), (70, 150, 255), (255, 70, 70)


def draw(img_path: Path, gt: np.ndarray, pred: np.ndarray, conf: np.ndarray,
         polys: list, matched: set, out_path: Path, width: int = 7) -> None:
    im = Image.open(img_path).convert("RGBA")
    if polys:
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        for poly in polys:
            if len(poly) >= 3:
                od.polygon([tuple(v) for v in poly], fill=(255, 130, 0, 110),
                           outline=(255, 160, 0, 255))
        im = Image.alpha_composite(im, ov)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    for b in gt:
        d.rectangle([float(v) for v in b], outline=GREEN, width=width + 2)
    for i, b in enumerate(pred):
        color = BLUE if i in matched else RED
        d.rectangle([float(v) for v in b], outline=color, width=width)
        d.text((float(b[0]) + 4, float(b[1]) + 4), f"{conf[i]:.2f}", fill=color)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, quality=88)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--predictions", type=Path, required=True)
    p.add_argument("--boxing-root", type=Path, required=True)
    p.add_argument("--mode", choices=("box", "seg"), required=True)
    p.add_argument("--conf", type=float, default=0.20, help="운용 임계값")
    p.add_argument("--per-kind", type=int, default=12, help="종류마다 몇 장")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    label_dir = args.boxing_root / "labels" / "train"
    img_dir = args.boxing_root / "images" / "train"
    rows = []
    for f in sorted(args.predictions.glob(f"{args.mode}_fold*.json")):
        rows.extend(json.loads(f.read_text(encoding="utf-8")))
    if not rows:
        raise SystemExit(f"예측 원본이 없다: {args.predictions}")

    buckets = {"miss": [], "falsepos": [], "hit": []}
    manifest = []
    for r in rows:
        stem = Path(r["image"]).stem
        gt = gt_boxes(label_dir / f"{stem}.txt", r["width"], r["height"])
        keep = np.array(r["conf"]) >= args.conf if r["conf"] else np.zeros(0, dtype=bool)
        pred = np.array(r["boxes"])[keep] if len(keep) else np.zeros((0, 4))
        conf = np.array(r["conf"])[keep] if len(keep) else np.zeros(0)
        order = np.argsort(-conf) if len(conf) else np.array([], dtype=int)
        pred, conf = (pred[order], conf[order]) if len(order) else (pred, conf)

        matched, hit_gt = set(), 0
        if len(pred) and len(gt):
            ious = iou_matrix(pred, gt)
            used = set()
            for i in range(len(pred)):
                best, bj = 0.0, -1
                for j in range(len(gt)):
                    if j not in used and ious[i, j] > best:
                        best, bj = ious[i, j], j
                if best >= 0.3:
                    used.add(bj); matched.add(i); hit_gt += 1

        item = (r, gt, pred, conf, matched)
        if len(gt) and hit_gt < len(gt):
            buckets["miss"].append(item)
        elif len(gt) == 0 and len(pred):
            buckets["falsepos"].append(item)
        elif len(gt) and hit_gt == len(gt) and not (set(range(len(pred))) - matched):
            buckets["hit"].append(item)

    for kind, items in buckets.items():
        items.sort(key=lambda x: Path(x[0]["image"]).stem)
        for r, gt, pred, conf, matched in items[:args.per_kind]:
            stem = Path(r["image"]).stem
            cls = stem.split("__")[0]
            out_path = args.out / args.mode / kind / f"{cls}__{stem[-28:]}.jpg"
            polys = r.get("polygons") if args.mode == "seg" else None
            draw(img_dir / r["image"], gt, pred, conf, polys or [], matched, out_path)
            manifest.append({"kind": kind, "mode": args.mode, "category": cls,
                             "image": r["image"], "fold": r["fold"],
                             "n_gt": int(len(gt)), "n_pred": int(len(pred)),
                             "n_matched": len(matched), "file": str(out_path)})
        print(f"  {kind:<9} 후보 {len(items):>4}장 중 {min(len(items), args.per_kind)}장 저장")

    (args.out / f"{args.mode}_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {args.out / args.mode}  ({len(manifest)}장)")


if __name__ == "__main__":
    main()
