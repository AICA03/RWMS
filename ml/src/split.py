"""세션(DIRECTORY) 단위 분할 파일을 만든다 — 방식 C (BR-02).

클래스마다 val·test 배치 수를 비율로 정한다(최소 배치 수 보장). 그 배치 수 안에서
① config의 층화 속성(강종·이음 형태)이 val·test에서 빠지지 않고
② 이미지 비율이 목표에 가장 가까운 배정을 무작위 탐색으로 고른다.
만든 분할 파일은 덮어쓰지 않는다 — 비율을 바꾸려면 새 파일 이름을 쓴다.

사용: WELD_DATA_ROOT=<데이터 경로> python src/split.py --config experiments/configs/exp-0001.yaml
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

from config import load_config

ROOT = Path(__file__).resolve().parent.parent
PARTS = ("train", "val", "test")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_batches(root: Path, manifest: str, strata: list) -> dict:
    """manifest를 배치 단위로 묶고 배치별 샘플·이미지 수를 센다."""
    batches = {}
    with open(root / manifest, encoding="utf-8-sig", newline="") as f:
        for rec in csv.DictReader(f):
            batch = batches.setdefault(
                rec["DIRECTORY"],
                {"id": rec["DIRECTORY"], "cls": rec["CATEGORY"], "samples": [], "images": 0, **{k: rec[k] for k in strata}},
            )
            img_dir = root / rec["SUBDIRS"] / "images"
            batch["samples"].append(rec["SUBDIRS"])
            batch["images"] += len(list(img_dir.glob("*.jpg"))) if img_dir.is_dir() else 0
    return batches


def assign_class(bs: list, n_val: int, n_test: int, strata: list, strata_min: int, iters: int, rng: random.Random):
    """한 클래스의 배치를 나눈다. (층화 누락 수, 이미지 비율 편차)가 가장 작은 배정을 고른다."""
    total = sum(b["images"] for b in bs)
    target = {"val": total * n_val / len(bs), "test": total * n_test / len(bs)}
    # 모든 배치가 같은 값이면 저절로 들어가므로, 일부 배치에만 있는 값만 필수로 본다
    required = [(k, v) for k in strata for v, c in Counter(b[k] for b in bs).items() if strata_min <= c < len(bs)]
    best_key, best = None, None
    for _ in range(iters):
        order = bs[:]
        rng.shuffle(order)
        cand = {"val": order[:n_val], "test": order[n_val : n_val + n_test], "train": order[n_val + n_test :]}
        misses = sum(1 for k, v in required for p in ("val", "test") if not any(b[k] == v for b in cand[p]))
        deviation = sum(abs(sum(b["images"] for b in cand[p]) - target[p]) for p in ("val", "test")) / total
        key = (misses, deviation)
        if best_key is None or key < best_key:
            best_key, best = key, cand
    return best, best_key


def validate(splits: dict, batches: dict) -> None:
    """BR-02 검증 — 하나라도 어긋나면 파일을 쓰지 않는다."""
    sets = {p: set(splits[p]) for p in PARTS}
    for a, b in (("train", "val"), ("train", "test"), ("val", "test")):
        if sets[a] & sets[b]:
            raise ValueError(f"배치 교집합 발생 {a}∩{b}: {sorted(sets[a] & sets[b])[:5]}")
    if set().union(*sets.values()) != set(batches):
        raise ValueError("배정되지 않은 배치가 있다")
    duplicated = [s for s, c in Counter(s for b in batches.values() for s in b["samples"]).items() if c > 1]
    if duplicated:
        raise ValueError(f"한 샘플이 여러 배치에 속한다: {duplicated[:5]}")


def make_split(cfg: dict) -> dict:
    data, conf = cfg["data"], cfg["data"]["split"]
    ratios = conf["ratios"]
    if abs(sum(ratios[p] for p in PARTS) - 1.0) > 1e-9:
        raise ValueError(f"비율 합이 1이 아니다: {ratios}")
    root = Path(data["root"])
    batches = read_batches(root, data["manifest"], conf["strata"])
    rng = random.Random(conf["seed"])
    splits = {p: [] for p in PARTS}
    per_class = {}
    for cls in sorted({b["cls"] for b in batches.values()}):
        bs = sorted((b for b in batches.values() if b["cls"] == cls), key=lambda b: b["id"])
        n_val = max(conf["min_batches_per_class"]["val"], int(len(bs) * ratios["val"] + 0.5))
        n_test = max(conf["min_batches_per_class"]["test"], int(len(bs) * ratios["test"] + 0.5))
        if len(bs) - n_val - n_test < 1:
            raise ValueError(f"{cls}: 배치 {len(bs)}개로는 val {n_val} + test {n_test}를 뺄 수 없다")
        chosen, (misses, deviation) = assign_class(
            bs, n_val, n_test, conf["strata"], conf["strata_min_batches"], conf["search_iters"], rng
        )
        per_class[cls] = {
            p: {
                "batches": len(chosen[p]),
                "samples": sum(len(b["samples"]) for b in chosen[p]),
                "images": sum(b["images"] for b in chosen[p]),
            }
            for p in PARTS
        }
        per_class[cls]["strata_misses"] = misses
        per_class[cls]["image_share_deviation"] = round(deviation, 4)
        for p in PARTS:
            splits[p].extend(sorted(b["id"] for b in chosen[p]))
    validate(splits, batches)
    totals = {p: {k: sum(per_class[c][p][k] for c in per_class) for k in ("batches", "samples", "images")} for p in PARTS}
    return {
        "file": conf["file"],
        "created": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "method": conf["method"],
        "by": conf["by"],
        "seed": conf["seed"],
        "ratios": ratios,
        "min_batches_per_class": conf["min_batches_per_class"],
        "strata": conf["strata"],
        "strata_min_batches": conf["strata_min_batches"],
        "manifest_sha256": sha256(root / data["manifest"]),
        "validation": "passed — 배치 교집합 0 · 모든 배치 배정 · 샘플 중복 없음",
        "totals": totals,
        "per_class": per_class,
        "splits": splits,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    cfg = load_config(parser.parse_args().config)
    out = ROOT / cfg["data"]["split"]["file"]
    if out.exists():
        raise SystemExit(f"{out}이 이미 있다 — 분할은 고정이므로 덮어쓰지 않는다")
    result = make_split(cfg)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    totals = result["totals"]
    all_images = sum(totals[p]["images"] for p in PARTS)
    print(f"저장: {out}")
    print("이미지 " + " / ".join(f"{p} {totals[p]['images']} ({100 * totals[p]['images'] / all_images:.1f}%)" for p in PARTS))
    print("층화 누락 합계:", sum(v["strata_misses"] for v in result["per_class"].values()))


if __name__ == "__main__":
    main()
