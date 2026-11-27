"""CAM 이 실제 결함 위치를 짚는지 검증한다. 학습 0회 · 새 라벨 0개.

왜 이 검증이 필요한가
  CAM 의 클래스 평균 위치가 한 곳에 몰리는 것은 위치 정보가 없다는 뜻이 아니다 —
  결함이 실제로 비드 중앙에 몰려 있기 때문이다. 박스의 진짜 문제는 클래스 간 구분이
  아니라 **이미지 안에서 어디를 짚느냐**였다(비드 전체를 감싸므로 아무 데도 안 짚는다).

  그걸 검증하려면 "결함마다 친 박스"가 필요한데, 1차 박싱 데이터 238장에 그것이 있다.
  현행 v9 라벨(이미지당 박스 1개)로는 검증할 수 없다.

무엇을 재나
  ① 적중률 — CAM 최대점이 정답 결함 박스 안에 들어가나
  ② 에너지 배율 — 박스 안 CAM 에너지 비율 ÷ 박스 면적 비율.
     1이면 아무 데나 보는 것, 1보다 크면 결함 쪽에 몰리는 것.
     7x7 특징맵에서는 최대점 하나보다 이쪽이 견고하다.

  비교 기준은 "무작위로 찍었을 때"다 — 박스 면적 비율이 그 값이다.

누수 방지 — 각 이미지는 그 이미지를 학습하지 않은 조각의 모델로만 본다.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import load_config  # noqa: E402
from transforms import build_transform  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def read_boxes(p: Path):
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        f = line.split()
        if len(f) >= 5:
            _, cx, cy, w, h = f[:5]
            out.append((float(cx), float(cy), float(w), float(h)))
    return out


def box_mask(boxes, h, w):
    """특징맵 격자에서 박스가 덮는 비율 마스크 (0~1)."""
    m = np.zeros((h, w), dtype=np.float64)
    for cx, cy, bw, bh in boxes:
        x0, x1 = (cx - bw / 2) * w, (cx + bw / 2) * w
        y0, y1 = (cy - bh / 2) * h, (cy + bh / 2) * h
        for i in range(max(0, int(np.floor(y0))), min(h, int(np.ceil(y1)))):
            for j in range(max(0, int(np.floor(x0))), min(w, int(np.ceil(x1)))):
                ov = max(0.0, min(x1, j + 1) - max(x0, j)) * max(0.0, min(y1, i + 1) - max(y0, i))
                m[i, j] = max(m[i, j], ov)
    return m


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boxing-root", default="/data/data/stage3/multibox")
    parser.add_argument("--configs", default="experiments/configs/kfold5-f%d.yaml")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    # 조각 배정은 배치(DIRECTORY) 단위인데 박싱 파일명은 샘플 id 다. 준비 폴더의 index.csv 로 잇는다.
    import csv as _csv

    fold_of, sample_to_dir, cfgs = {}, {}, []
    for k in range(args.folds):
        cfg = load_config(args.configs % k)
        cfgs.append(cfg)
        sp = json.loads((ROOT / cfg["data"]["split"]["file"]).read_text(encoding="utf-8"))
        for d in sp["splits"]["val"]:
            fold_of[d] = k
        prepared = Path(cfg["paths"]["prepared_root"]) / Path(cfg["data"]["split"]["file"]).stem
        idx = prepared / "index.csv"
        if idx.exists() and not sample_to_dir:
            with open(idx, encoding="utf-8", newline="") as f:
                for r in _csv.DictReader(f):
                    sample_to_dir[r["sample"]] = r["directory"]
    print("샘플→배치 매핑 %d건 · 조각 배정된 배치 %d개" % (len(sample_to_dir), len(fold_of)))

    lab_dir = Path(args.boxing_root) / "labels_multi" / "train"
    img_dir = Path(args.boxing_root) / "images" / "train"
    items = defaultdict(list)     # fold -> [(cls, img_path, boxes)]
    skipped = 0
    for lp in sorted(lab_dir.glob("*.txt")):
        parts = lp.stem.split("__")
        if len(parts) < 3:
            skipped += 1
            continue
        cls, sample = parts[0], parts[1]
        k = fold_of.get(sample_to_dir.get(sample, ""))
        ip = img_dir / (lp.stem + ".jpg")
        if k is None or not ip.exists():
            skipped += 1
            continue
        items[k].append((cls, ip, read_boxes(lp)))
    n_total = sum(len(v) for v in items.values())
    print("대상 %d장 (조각 배정 불가·이미지 없음 %d장 제외)" % (n_total, skipped))

    from ultralytics import YOLO

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    recs = []
    for k in sorted(items):
        cfg = cfgs[k]
        w = Path(cfg["paths"]["runs_root"]) / cfg["exp"]["id"] / ("seed%d" % cfg["seed"][0]) / "weights" / "best.pt"
        yolo = YOLO(str(w))
        names = {int(a): b for a, b in yolo.names.items()}
        model = yolo.model.float().to(device).eval()
        head = model.model[-1]
        W = head.linear.weight.detach()
        feat = {}
        hk = head.conv.register_forward_hook(lambda m, i, o: feat.__setitem__("x", o))
        tf = build_transform(cfg["data"]["resize_mode"], cfg["data"]["imgsz"])
        with torch.no_grad():
            for cls, ip, boxes in items[k]:
                ci = next((a for a, b in names.items() if b == cls), None)
                if ci is None or not boxes:
                    continue
                with Image.open(ip) as im:
                    x = tf(im.convert("RGB")).unsqueeze(0).to(device)
                model(x)
                fm = feat["x"][0]
                cam = torch.einsum("c,chw->hw", W[ci], fm).cpu().numpy()
                fh, fw = cam.shape
                m = box_mask(boxes, fh, fw)
                c = cam - cam.min()
                tot = c.sum()
                if tot <= 0:
                    continue
                area = m.sum() / (fh * fw)
                inside = float((c * m).sum() / tot)
                pi, pj = np.unravel_index(int(c.argmax()), c.shape)
                recs.append({"fold": k, "cls": cls, "area": area, "inside": inside, "grid": [fh, fw],
                             "lift": inside / area if area > 0 else None,
                             "hit": float(m[pi, pj] > 0.5), "n_boxes": len(boxes)})
        hk.remove()

    print()
    print("=" * 76)
    grids = sorted({tuple(r["grid"]) for r in recs})
    gtxt = " · ".join("%dx%d" % g for g in grids)
    print("CAM 이 실제 결함 위치를 짚는가 — %d장 · 특징맵 %s (셀 %d개)"
          % (len(recs), gtxt, grids[0][0] * grids[0][1] if len(grids) == 1 else -1))
    print("=" * 76)
    lifts = np.array([r["lift"] for r in recs if r["lift"]])
    hits = np.array([r["hit"] for r in recs])
    areas = np.array([r["area"] for r in recs])
    print("박스가 덮는 면적 비율 (무작위로 찍었을 때 기대 적중률) : %.3f" % areas.mean())
    print("CAM 최대점 적중률                                   : %.3f" % hits.mean())
    print("에너지 배율 (박스 안 에너지 ÷ 면적 비율)              : %.3f ± %.3f" % (lifts.mean(), lifts.std()))
    print()
    if lifts.mean() > 1.15 and hits.mean() > areas.mean() * 1.2:
        print("판정: **CAM 이 결함 쪽을 본다.** 무작위보다 확실히 낫다.")
    elif lifts.mean() > 1.05:
        print("판정: 약하게 결함 쪽을 본다. 7x7 해상도 한계가 있으니 고해상도 입력에서 재확인할 가치가 있다.")
    else:
        print("판정: **무작위와 구분되지 않는다.** 현재 입력·해상도로는 CAM 에서 위치를 얻을 수 없다.")
    print()
    print("%-26s %5s %8s %8s %8s" % ("클래스", "장수", "면적비", "적중률", "배율"))
    by = defaultdict(list)
    for r in recs:
        by[r["cls"]].append(r)
    for c in sorted(by, key=lambda c: -np.mean([r["lift"] for r in by[c] if r["lift"]])):
        v = by[c]
        ls = [r["lift"] for r in v if r["lift"]]
        print("%-26s %5d %8.3f %8.3f %8.3f" % (c, len(v), np.mean([r["area"] for r in v]),
                                               np.mean([r["hit"] for r in v]), np.mean(ls)))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps({"n": len(recs), "records": recs}, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    print("저장: %s" % args.out)


if __name__ == "__main__":
    main()
