"""다중 박스 실험 — 1차 박싱 데이터를 검증하고 통제 실험용 라벨 두 벌을 만든다.

묻는 것
  "결함마다 박스를 따로 치면 위치를 구분할 수 있는가"

왜 통제 실험이어야 하나
  현행 v9(1,031장)와 1차 데이터(299장)를 그냥 비교하면 데이터 규모가 달라 교란된다.
  그래서 **같은 299장·같은 5조각**에서 라벨 형식만 바꿔 비교한다.
    multi  : 1차 박싱 그대로 (결함마다 박스 하나, 471개)
    single : 같은 이미지의 박스들을 감싸는 외접 박스 하나 (v9 기준을 흉내낸 것)
  차이는 라벨 형식 하나뿐이다.

검증 (3단계와 같은 규격)
  - 이미지 -> 배치 매핑. 샘플ID 는 유일하지 않으므로 원본 파일명까지 본다
  - 배치를 공식 분할과 원본 이름으로 대조. 시험셋 배치가 있으면 중단한다
  - 배치 단위 5조각을 만들고 조각 간 교집합 0건을 확인한다 (BR-02)
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def sample_to_batches(data_root: Path) -> dict:
    out: dict[str, list[str]] = {}
    for batch in sorted(os.listdir(data_root)):
        bp = data_root / batch
        if not bp.is_dir():
            continue
        for sample in sorted(os.listdir(bp)):
            if (bp / sample).is_dir():
                out.setdefault(sample, []).append(batch)
    return out


def resolve_batch(data_root: Path, cands: list[str], sample: str, filename: str) -> str:
    if len(cands) == 1:
        return cands[0]
    hits = [b for b in cands if (data_root / b / sample / "images" / filename).exists()]
    if len(hits) != 1:
        raise SystemExit(f"배치를 특정하지 못했다: {sample}/{filename} 후보 {cands}")
    return hits[0]


def read_boxes(path: Path) -> list[list[float]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        t = line.split()
        if len(t) >= 5:
            out.append([float(v) for v in t[1:5]])   # cx cy w h (정규화)
    return out


def to_single(boxes: list[list[float]]) -> list[float]:
    """박스들을 감싸는 외접 박스 하나 — v9 의 '비드 전체 하나' 를 흉내낸다."""
    a = np.array(boxes)
    x1 = (a[:, 0] - a[:, 2] / 2).min(); x2 = (a[:, 0] + a[:, 2] / 2).max()
    y1 = (a[:, 1] - a[:, 3] / 2).min(); y2 = (a[:, 1] + a[:, 3] / 2).max()
    return [(x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1]


def geometry(labels: dict) -> dict:
    rows = [(stem.split("__")[0], b) for stem, bs in labels.items() for b in bs]
    if not rows:
        return {}
    a = np.array([r[1] for r in rows])
    per = {}
    for cls in sorted({r[0] for r in rows}):
        v = np.array([r[1] for r in rows if r[0] == cls])
        per[cls] = {"n": len(v), "cx": round(float(v[:, 0].mean()), 4),
                    "cy": round(float(v[:, 1].mean()), 4),
                    "area": round(float((v[:, 2] * v[:, 3]).mean()), 5)}
    return {"n_boxes": len(rows),
            "cx_mean": round(float(a[:, 0].mean()), 4), "cx_std": round(float(a[:, 0].std()), 4),
            "cy_mean": round(float(a[:, 1].mean()), 4), "cy_std": round(float(a[:, 1].std()), 4),
            "area_mean": round(float((a[:, 2] * a[:, 3]).mean()), 5),
            "area_std": round(float((a[:, 2] * a[:, 3]).std()), 5),
            "per_class": per}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True, help="weld_defect_1cls_v3 폴더")
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--split-file", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True, help="정리된 데이터셋을 만들 곳")
    p.add_argument("--k", type=int, default=5)
    args = p.parse_args()

    split = json.loads(args.split_file.read_text(encoding="utf-8"))
    part_of = {b: part for part in ("train", "val", "test") for b in split["splits"][part]}

    # ── 1. 라벨 있는 이미지만 추린다 ────────────────────────────
    label_files = sorted(args.source.glob("labels/*/*.txt"))
    img_index = {p.stem: p for p in args.source.glob("images/*/*.jpg")}
    labels, no_image = {}, []
    for lf in label_files:
        if lf.stem not in img_index:
            no_image.append(lf.stem)
            continue
        boxes = read_boxes(lf)
        if boxes:
            labels[lf.stem] = boxes
    print(f"라벨 파일 {len(label_files)}개 · 이미지 {len(img_index)}장")
    print(f"박스가 있는 이미지 {len(labels)}장 · 박스 {sum(len(v) for v in labels.values())}개")
    if no_image:
        print(f"  이미지를 못 찾은 라벨 {len(no_image)}개 — 제외")
    unlabeled = sorted(set(img_index) - set(labels))
    print(f"  라벨 없는 이미지 {len(unlabeled)}장 — 클래스 분포 "
          f"{dict(Counter(s.split('__')[0] for s in unlabeled).most_common(4))}")

    # ── 2. 배치 대조 ───────────────────────────────────────────
    s2b = sample_to_batches(args.data_root)
    batch_of, ambiguous = {}, 0
    for stem in labels:
        _, sample, filename = stem.split("__")
        cands = s2b.get(sample)
        if not cands:
            raise SystemExit(f"샘플 {sample} 를 배치에 잇지 못했다")
        if len(cands) > 1:
            ambiguous += 1
        batch_of[stem] = resolve_batch(args.data_root, cands, sample, filename + ".jpg")
    counts = Counter(part_of.get(b, "?") for b in batch_of.values())
    print(f"\n배치 {len(set(batch_of.values()))}개 · 중복 샘플ID 확정 {ambiguous}장")
    print(f"공식 분할 대조 — {dict(counts)}")
    unknown = {b for b in batch_of.values() if b not in part_of}
    if unknown:
        raise SystemExit(f"공식 분할에 없는 배치 {len(unknown)}개: {sorted(unknown)[:5]}")
    if counts["test"]:
        bad = sorted({s for s, b in batch_of.items() if part_of[b] == "test"})
        print(f"⚠️ 시험셋 배치 이미지 {len(bad)}장 — 제외한다 (7단계까지 열지 않는다)")
        for s in bad:
            labels.pop(s, None); batch_of.pop(s, None)
        print(f"   제외 후 {len(labels)}장")

    # ── 3. 배치 단위 5조각 ─────────────────────────────────────
    by_batch = defaultdict(list)
    for stem, b in batch_of.items():
        by_batch[b].append(stem)
    order = sorted(by_batch, key=lambda b: (-len(by_batch[b]), b))   # 큰 배치부터 고르게
    folds = [[] for _ in range(args.k)]
    sizes = [0] * args.k
    for b in order:
        i = int(np.argmin(sizes))
        folds[i].extend(sorted(by_batch[b])); sizes[i] += len(by_batch[b])
    for i in range(args.k):
        for j in range(i + 1, args.k):
            if set(folds[i]) & set(folds[j]):
                raise SystemExit(f"조각 {i}와 {j}가 겹친다 — BR-02 위반")
    print(f"\n조각 {args.k}개 — 이미지 {[len(f) for f in folds]} · 조각 간 교집합 0건")

    # ── 4. 라벨 두 벌 만들기 ───────────────────────────────────
    single = {s: [to_single(v)] for s, v in labels.items()}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "images" / "train").mkdir(parents=True, exist_ok=True)
    for variant, data in (("multi", labels), ("single", single)):
        d = args.out / f"labels_{variant}" / "train"
        d.mkdir(parents=True, exist_ok=True)
        for stem, boxes in data.items():
            d.joinpath(f"{stem}.txt").write_text(
                "\n".join("0 " + " ".join(f"{v:.6f}" for v in b) for b in boxes) + "\n",
                encoding="utf-8")
    for stem in labels:
        dst = args.out / "images" / "train" / f"{stem}.jpg"
        if not dst.exists():
            shutil.copy2(img_index[stem], dst)
    (args.out / "folds.json").write_text(json.dumps({
        "k": args.k,
        "folds": [[f"train/{s}.jpg" for s in f] for f in folds],
        "batch_of_fold": {b: i for i, f in enumerate(folds) for b in {batch_of[s] for s in f}},
    }, ensure_ascii=False), encoding="utf-8")

    gm, gs = geometry(labels), geometry(single)
    print(f"\n=== 라벨 기하 비교 (같은 {len(labels)}장) ===")
    print(f"  {'':<10} {'박스':>6} {'중심x std':>10} {'중심y std':>10} {'평균면적':>10}")
    print(f"  {'multi':<10} {gm['n_boxes']:>6} {gm['cx_std']:>10.4f} {gm['cy_std']:>10.4f} {gm['area_mean']:>10.5f}")
    print(f"  {'single':<10} {gs['n_boxes']:>6} {gs['cx_std']:>10.4f} {gs['cy_std']:>10.4f} {gs['area_mean']:>10.5f}")

    (args.out / "index.json").write_text(json.dumps({
        "source": str(args.source), "n_images": len(labels),
        "batch_match": dict(counts), "fold_sizes": [len(f) for f in folds],
        "geometry": {"multi": gm, "single": gs},
        "batch_of": batch_of,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {args.out}")


if __name__ == "__main__":
    main()
