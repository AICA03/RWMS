"""3단계 — 세그멘테이션(B)의 정답 마스크를 만든다.

원본 Intel 데이터에는 마스크가 없다. 사람이 친 박스를 프롬프트로 SAM 에 넣어
비드 윤곽만 오려낸다. 원본은 `detect_seg/code/colab_seg_v9.ipynb` 셀 2다.

우리 환경에 맞춰 바꾼 것
  - Colab 경로·매직을 걷어내고 인자로 받는다
  - 마스크를 박싱 폴더의 labels_seg/train/ 에 쓴다 (이미지는 검출과 공유)
  - 채움비 통계를 JSON 으로 남겨 보고서가 품질을 싣게 한다

채움비(fill ratio) = 마스크 면적 / 정답 박스 면적
  0.85 이상이면 FULL — 박스를 통째로 덮은 것이라 윤곽을 못 딴 것이다
  0.05 미만이면 TINY — 거의 아무것도 못 잡은 것이다
  원본 실측은 중앙값 0.31, 정상 97%, 실패 0개였다
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def poly_area(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))


def thin(p: np.ndarray, cap: int = 200) -> np.ndarray:
    """꼭짓점이 너무 많으면 라벨 파일이 커지고 학습이 느려진다. 균등 간격으로 줄인다."""
    return p if len(p) <= cap else p[np.linspace(0, len(p) - 1, cap).astype(int)]


def read_gt_boxes(label_path: Path, w: int, h: int) -> list[list[float]]:
    """YOLO 정규화 박스를 픽셀 xyxy 로."""
    out = []
    if not label_path.exists():
        return out
    for line in label_path.read_text(encoding="utf-8").splitlines():
        t = line.split()
        if len(t) >= 5:
            cx, cy, bw, bh = (float(v) for v in t[1:5])
            out.append([(cx - bw / 2) * w, (cy - bh / 2) * h,
                        (cx + bw / 2) * w, (cy + bh / 2) * h])
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--boxing-root", type=Path, required=True)
    p.add_argument("--weights-dir", type=Path, required=True)
    p.add_argument("--out-json", type=Path, required=True, help="채움비 통계 저장 위치")
    p.add_argument("--limit", type=int, default=0, help="0이 아니면 그 장수만 (점검용)")
    args = p.parse_args()

    os.chdir(args.weights_dir)  # SAM 가중치가 현재 폴더에 받아진다
    from ultralytics import SAM

    try:
        sam, sam_name = SAM("sam2.1_b.pt"), "sam2.1_b.pt"
    except Exception:
        sam, sam_name = SAM("sam_b.pt"), "sam_b.pt"
    print(f"SAM: {sam_name}")

    img_dir = args.boxing_root / "images" / "train"
    box_dir = args.boxing_root / "labels" / "train"
    seg_dir = args.boxing_root / "labels_seg" / "train"
    seg_dir.mkdir(parents=True, exist_ok=True)

    images = sorted(img_dir.glob("*.jpg"))
    if args.limit:
        images = images[:args.limit]
    print(f"대상 {len(images)}장")

    fills, empty = [], 0
    for n, ip in enumerate(images, 1):
        stem = ip.stem
        out_path = seg_dir / f"{stem}.txt"
        w, h = Image.open(ip).size
        boxes = read_gt_boxes(box_dir / f"{stem}.txt", w, h)
        if not boxes:                      # 정상 판재 — 정답이 없으므로 빈 라벨
            out_path.write_text("", encoding="utf-8")
            empty += 1
            continue

        res = sam(str(ip), bboxes=boxes, verbose=False)[0]
        polys = list(res.masks.xy) if res.masks is not None else []
        lines = []
        for i, b in enumerate(boxes):
            barea = (b[2] - b[0]) * (b[3] - b[1])
            if i >= len(polys) or len(polys[i]) < 3:
                fills.append((stem, 0.0))
                continue
            poly = thin(np.asarray(polys[i], dtype=float))
            fills.append((stem, round(float(poly_area(poly) / max(barea, 1e-9)), 4)))
            q = np.clip(poly / np.array([w, h]), 0.0, 1.0)
            lines.append("0 " + " ".join(f"{v:.6f}" for v in q.reshape(-1)))
        out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        if n % 100 == 0:
            print(f"  {n}/{len(images)}")

    def grade(v: float) -> str:
        return "FULL" if v >= 0.85 else ("TINY" if v < 0.05 else "ok")

    tally = collections.Counter(grade(v) for _, v in fills)
    print(f"\n마스크 {len(fills)}개 · ok {tally['ok']} · FULL {tally['FULL']} · TINY {tally['TINY']}")
    print(f"정상 판재(빈 라벨) {empty}장")
    print(f"\n{'클래스':<30} {'전체':>6} {'ok':>5} {'FULL':>5} {'TINY':>5} {'채움비중앙':>10}")
    per_class = {}
    for cls in sorted({s.split("__")[0] for s, _ in fills}):
        vals = [v for s, v in fills if s.split("__")[0] == cls]
        t = collections.Counter(grade(v) for v in vals)
        med = float(np.median(vals))
        per_class[cls] = {"n": len(vals), "ok": t["ok"], "full": t["FULL"],
                          "tiny": t["TINY"], "fill_median": round(med, 4)}
        print(f"{cls:<30} {len(vals):>6} {t['ok']:>5} {t['FULL']:>5} {t['TINY']:>5} {med:>10.2f}")

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps({
        "sam": sam_name,
        "n_masks": len(fills),
        "n_empty_labels": empty,
        "overall": dict(tally),
        "fill_median": round(float(np.median([v for _, v in fills])), 4) if fills else None,
        "per_class": per_class,
        "fills": fills,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {args.out_json}")


if __name__ == "__main__":
    main()
