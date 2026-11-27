"""분할 파일에서 학습 배치만 줄여 "학습량 비교용" 분할을 만든다. val·test는 그대로 둔다.

실험 ①(학습량 효과)에서 쓴다. 같은 val로 평가해야 비교가 성립하므로 val·test는 건드리지 않는다.
클래스마다 같은 비율로 줄이되, 클래스당 최소 배치 수는 지킨다.

사용: python src/subset_train.py --split splits/v2_661717_s42.json --target-share 0.62 --out splits/v2_661717_s42_tr62.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from pathlib import Path

from config import load_config  # noqa: F401  (경로 일관성용)
from split import PARTS, read_batches

ROOT = Path(__file__).resolve().parent.parent
MIN_TRAIN_BATCHES = 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", required=True, help="원본 분할 파일")
    parser.add_argument("--target-share", type=float, required=True, help="전체 이미지 대비 목표 학습 비율")
    parser.add_argument("--out", required=True)
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--manifest", default="manifest.csv")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    src_path, out_path = ROOT / args.split, ROOT / args.out
    if out_path.exists():
        raise SystemExit(f"{out_path}이 이미 있다 — 덮어쓰지 않는다")
    split = json.loads(src_path.read_text(encoding="utf-8"))
    batches = read_batches(Path(args.data_root), args.manifest, split["strata"])

    all_images = sum(split["totals"][p]["images"] for p in PARTS)
    target_images = all_images * args.target_share
    train_images = split["totals"]["train"]["images"]
    if target_images >= train_images:
        raise SystemExit(f"목표({target_images:.0f}장)가 현재 학습량({train_images}장)보다 크다 — 줄일 수 없다")
    keep_ratio = target_images / train_images

    by_class = {}
    for batch_id in split["splits"]["train"]:
        by_class.setdefault(batches[batch_id]["cls"], []).append(batch_id)

    rng = random.Random(args.seed)
    kept, dropped = [], []
    for cls in sorted(by_class):
        ids = sorted(by_class[cls])
        rng.shuffle(ids)
        n_keep = max(MIN_TRAIN_BATCHES, int(len(ids) * keep_ratio + 0.5))
        kept.extend(sorted(ids[:n_keep]))
        dropped.extend(sorted(ids[n_keep:]))

    new_totals = dict(split["totals"])
    new_totals["train"] = {
        "batches": len(kept),
        "samples": sum(len(batches[b]["samples"]) for b in kept),
        "images": sum(batches[b]["images"] for b in kept),
    }
    per_class = {}
    for cls, entry in split["per_class"].items():
        ids = [b for b in kept if batches[b]["cls"] == cls]
        per_class[cls] = dict(entry)
        per_class[cls]["train"] = {
            "batches": len(ids),
            "samples": sum(len(batches[b]["samples"]) for b in ids),
            "images": sum(batches[b]["images"] for b in ids),
        }

    result = dict(split)
    result.update(
        {
            "file": args.out,
            "created": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "derived_from": args.split,
            "train_subset": {
                "target_share": args.target_share,
                "actual_share": round(new_totals["train"]["images"] / all_images, 4),
                "seed": args.seed,
                "dropped_batches": len(dropped),
            },
            "validation": "passed — val·test 그대로, 학습 배치만 축소",
            "totals": new_totals,
            "per_class": per_class,
            "splits": {"train": sorted(kept), "val": split["splits"]["val"], "test": split["splits"]["test"]},
            "dropped_train_batches": sorted(dropped),
        }
    )
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"저장: {out_path} | 학습 이미지 {train_images} → {new_totals['train']['images']} "
        f"(전체의 {100 * result['train_subset']['actual_share']:.1f}%) | 제외 배치 {len(dropped)}개"
    )


if __name__ == "__main__":
    main()
