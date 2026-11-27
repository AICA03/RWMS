"""분할 비율 후보를 추리기 위한 스캔 — 비율마다 클래스별 배치가 어떻게 나뉘는지 계산한다.

배치는 정수 개로만 나뉘므로, 이름이 다른 비율이 사실상 같은 분할이 되기도 한다.
이 스캔으로 "실제로 서로 다른 분할"이 무엇인지 찾아 후보를 고른다. 결과는 보고서가 읽는다.

사용: WELD_DATA_ROOT=<경로> python src/scan_ratios.py --out splits/ratio_scan.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from split import read_batches

ROOT = Path(__file__).resolve().parent.parent
MIN_B = 2


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="splits/ratio_scan.json")
    parser.add_argument("--data-root", default=os.environ.get("WELD_DATA_ROOT"))
    parser.add_argument("--manifest", default="manifest.csv")
    parser.add_argument("--from-share", type=float, default=0.10)
    parser.add_argument("--to-share", type=float, default=0.25)
    args = parser.parse_args()
    if not args.data_root:
        raise SystemExit("WELD_DATA_ROOT가 필요하다")

    batches = read_batches(Path(args.data_root), args.manifest, ["STEEL_TYPE", "WELD_TYPE"])
    by_class = {}
    for batch in batches.values():
        entry = by_class.setdefault(batch["cls"], {"batches": 0, "images": 0})
        entry["batches"] += 1
        entry["images"] += batch["images"]
    total_images = sum(c["images"] for c in by_class.values())
    order = sorted(by_class, key=lambda c: (by_class[c]["batches"], c))

    rows = []
    step = 0.01
    share = args.from_share
    while share <= args.to_share + 1e-9:
        per_class, forced = {}, []
        val_images = test_images = 0
        for cls in order:
            n = by_class[cls]["batches"]
            raw = int(n * share + 0.5)
            k = max(MIN_B, raw)
            per_class[cls] = k
            if raw < MIN_B:
                forced.append(cls)
            # 방식 C는 클래스별로 배치 수만큼의 이미지 비율을 목표로 하므로 k/n으로 추정한다
            val_images += by_class[cls]["images"] * k / n
            test_images += by_class[cls]["images"] * k / n
        rows.append(
            {
                "share": round(share, 2),
                "label": "%d/%d/%d" % (round(100 - 200 * share), round(100 * share), round(100 * share)),
                "per_class_batches": per_class,
                "forced_to_min": forced,
                "min_val_test_batches": min(per_class.values()),
                "estimated_image_share": {
                    "train": round(1 - (val_images + test_images) / total_images, 3),
                    "val": round(val_images / total_images, 3),
                    "test": round(test_images / total_images, 3),
                },
            }
        )
        share += step

    result = {
        "total_images": total_images,
        "total_batches": len(batches),
        "min_batches_per_class": MIN_B,
        "classes": {cls: by_class[cls] for cls in order},
        "scan": rows,
    }
    out_path = ROOT / args.out
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"저장: {out_path}")
    print("클래스별 배치 수: " + " · ".join(f"{c} {by_class[c]['batches']}" for c in order))
    print()
    print(f"{'비율':>10} {'강제조정':>8} {'최소배치':>8}  예상 이미지 비율")
    for row in rows:
        est = row["estimated_image_share"]
        print(
            f"{row['label']:>10} {len(row['forced_to_min']):>8} {row['min_val_test_batches']:>8}"
            f"  {100 * est['train']:.1f} / {100 * est['val']:.1f} / {100 * est['test']:.1f}"
        )


if __name__ == "__main__":
    main()
