"""세션 단위 5-fold 분할을 만든다. 시험셋은 기존 분할의 것을 그대로 물려받아 계속 닫아둔다.

왜 필요한가
  같은 모델·같은 설정·같은 시드로 분할만 바꿨더니 mAP가 0.8470~0.9769로 움직였다(σ 0.0507).
  클래스별로는 더 심해서 Undercut 0.6884~1.0000, Warping 0.6974~1.0000 이다.
  표본 수는 분할마다 거의 같으므로(최대/최소 1.00~1.14) 원인은 "어느 세션이 평가에
  들어갔나" 하나뿐이다. 희귀 클래스는 val 에 2~3배치뿐이라 배치 하나의 난이도가
  클래스 성능을 통째로 좌우한다.

  무작위 재추첨을 여러 번 하는 것으로는 이 복권을 없앨 수 없다 — 어떤 세션은 끝내
  평가에 한 번도 안 들어간다. k-fold 는 모든 세션이 정확히 한 번씩 평가에 들어가므로
  fold 평균이 데이터 전체를 쓴다.

  per-fold val 은 기존보다 작아진다(희귀 클래스는 fold 당 1~2배치). 대신 5 fold 를
  합치면 그 클래스의 배치를 빠짐없이 한 번씩 본다. 단일 분할보다 나은 추정이다.

시험셋
  --from-split 이 가리키는 분할의 test 를 그대로 쓴다. fold 는 그 분할의 train+val 만
  나눈다. 시험셋은 7단계까지 열지 않는다(BR).

사용
  python src/split_kfold.py --config experiments/configs/kfold5-f0.yaml \
      --from-split splits/v2_661717_s42.json --folds 5
  (fold 5개 파일을 한 번에 만든다. config 의 data.split.file 은 검사에만 쓴다)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import sys
from collections import Counter
from pathlib import Path

from config import load_config
from split import PARTS, read_batches, sha256

ROOT = Path(__file__).resolve().parent.parent


def partition(bs: list, folds: int, strata: list, strata_min: int, iters: int, rng: random.Random):
    """한 클래스의 배치를 fold개로 나눈다. 이미지 수가 고르고 층화 값이 빠지지 않는 쪽을 고른다."""
    total = sum(b["images"] for b in bs)
    target = total / folds
    required = [(k, v) for k in strata for v, c in Counter(b[k] for b in bs).items() if strata_min <= c < len(bs)]
    best_key, best = None, None
    for _ in range(iters):
        order = bs[:]
        rng.shuffle(order)
        # 이미지 수가 큰 배치부터 가장 적게 찬 fold에 넣는다 — 고르게 퍼진다
        groups: list[list] = [[] for _ in range(folds)]
        for b in sorted(order, key=lambda x: -x["images"]):
            groups.sort(key=lambda g: sum(x["images"] for x in g))
            groups[0].append(b)
        misses = sum(1 for k, v in required for g in groups if not any(b[k] == v for b in g))
        deviation = sum(abs(sum(b["images"] for b in g) - target) for g in groups) / max(total, 1)
        empty = sum(1 for g in groups if not g)
        key = (empty, misses, deviation)
        if best_key is None or key < best_key:
            best_key, best = key, groups
    return best, best_key


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="데이터 경로·층화 규칙을 읽어올 config")
    parser.add_argument("--from-split", required=True, help="시험셋을 물려받을 분할 파일")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--prefix", default="kfold5_s42test", help="만들 파일 이름 앞부분")
    args = parser.parse_args()

    cfg = load_config(args.config)
    data, conf = cfg["data"], cfg["data"]["split"]
    root = Path(data["root"])

    src = json.loads((ROOT / args.from_split).read_text(encoding="utf-8"))
    manifest_sha = sha256(root / data["manifest"])
    if src["manifest_sha256"] != manifest_sha:
        raise SystemExit("manifest가 기준 분할을 만들 때와 다르다 — fold를 만들면 안 된다")

    batches = read_batches(root, data["manifest"], conf["strata"])
    test_ids = set(src["splits"]["test"])
    pool = {k: v for k, v in batches.items() if k not in test_ids}
    print("전체 배치 %d · 시험셋 %d(고정) · fold 대상 %d" % (len(batches), len(test_ids), len(pool)))

    rng = random.Random(conf["seed"])
    fold_ids: list[list[str]] = [[] for _ in range(args.folds)]
    per_class_folds = {}
    for cls in sorted({b["cls"] for b in pool.values()}):
        bs = sorted((b for b in pool.values() if b["cls"] == cls), key=lambda b: b["id"])
        if len(bs) < args.folds:
            print("  주의 %s: 배치 %d개 < fold %d개 — 빈 fold가 생긴다" % (cls, len(bs), args.folds))
        groups, (empty, misses, dev) = partition(
            bs, args.folds, conf["strata"], conf["strata_min_batches"], conf["search_iters"], rng
        )
        per_class_folds[cls] = {
            "batches_total": len(bs),
            "per_fold_batches": [len(g) for g in groups],
            "per_fold_images": [sum(b["images"] for b in g) for g in groups],
            "strata_misses": misses,
            "image_share_deviation": round(dev, 4),
            "empty_folds": empty,
        }
        for i, g in enumerate(groups):
            fold_ids[i].extend(sorted(b["id"] for b in g))

    # 모든 배치가 정확히 한 fold에만 — k-fold의 핵심 성질이므로 파일 쓰기 전에 검사한다
    seen = Counter(i for g in fold_ids for i in g)
    dup = [i for i, c in seen.items() if c > 1]
    if dup:
        raise SystemExit("한 배치가 여러 fold에 있다: %s" % dup[:5])
    if set(seen) != set(pool):
        raise SystemExit("fold에 배정되지 않은 배치가 있다: %d개" % len(set(pool) - set(seen)))
    if set(seen) & test_ids:
        raise SystemExit("fold에 시험셋 배치가 섞였다")

    out_paths = []
    for k in range(args.folds):
        val = sorted(fold_ids[k])
        train = sorted(i for j in range(args.folds) if j != k for i in fold_ids[j])
        splits = {"train": train, "val": val, "test": sorted(test_ids)}
        counts = {
            p: {
                "batches": len(splits[p]),
                "samples": sum(len(batches[i]["samples"]) for i in splits[p]),
                "images": sum(batches[i]["images"] for i in splits[p]),
            }
            for p in PARTS
        }
        per_class = {}
        for cls in per_class_folds:
            per_class[cls] = {
                p: {
                    "batches": sum(1 for i in splits[p] if batches[i]["cls"] == cls),
                    "images": sum(batches[i]["images"] for i in splits[p] if batches[i]["cls"] == cls),
                }
                for p in PARTS
            }
            per_class[cls]["strata_misses"] = per_class_folds[cls]["strata_misses"]
        result = {
            "file": "splits/%s_f%d.json" % (args.prefix, k),
            "created": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "method": "kfold",
            "by": conf["by"],
            "seed": conf["seed"],
            "fold": k,
            "folds": args.folds,
            "test_inherited_from": args.from_split,
            "ratios": {p: round(counts[p]["images"] / sum(counts[q]["images"] for q in PARTS), 4) for p in PARTS},
            "strata": conf["strata"],
            "manifest_sha256": manifest_sha,
            "validation": "passed — fold 간 교집합 0 · 모든 배치 한 fold에만 · 시험셋 분리",
            "totals": counts,
            "per_class": per_class,
            "fold_design": per_class_folds,
            "splits": splits,
        }
        out = ROOT / result["file"]
        if out.exists():
            raise SystemExit("%s이 이미 있다 — 분할은 고정이므로 덮어쓰지 않는다" % out)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        out_paths.append(out)
        print(
            "fold %d  train %5d / val %4d / test %4d 장  (%.1f/%.1f/%.1f%%)"
            % (k, counts["train"]["images"], counts["val"]["images"], counts["test"]["images"],
               100 * result["ratios"]["train"], 100 * result["ratios"]["val"], 100 * result["ratios"]["test"])
        )
    print("층화 누락 합계:", sum(v["strata_misses"] for v in per_class_folds.values()))
    print("클래스별 fold 배치 수:")
    for cls, v in sorted(per_class_folds.items()):
        print("  %-28s %s (합 %d)" % (cls, v["per_fold_batches"], v["batches_total"]))


if __name__ == "__main__":
    main()
