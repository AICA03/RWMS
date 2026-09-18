"""3단계 — 박싱 데이터를 검증하고 축 1 공통 평가셋을 확정한다.

하는 일
  1. weld_1cls_v9.zip 의 5조각 정의를 읽어 조각 간 교집합을 검사한다 (BR-02)
  2. 박싱 배치를 팀 공식 분할과 대조해 시험셋 오염을 막는다
  3. 축 1(이미지 단위 이상 탐지)의 공통 평가셋을 확정해 JSON 으로 남긴다
  4. --extract-to 를 주면 zip 을 학습 폴더로 푼다

배치 이름 대조 주의
  박싱 배치 이름의 숫자 접두는 이름의 일부다. 접두를 떼고 맞추면
  `11_excessive_convexity_1_…` 이 `excessive_convexity_1_…` 이라는 다른 배치와
  잘못 연결되어 "시험셋 오염" 이라는 거짓 경보가 난다. 원본 이름으로만 대조한다.

이미지 -> 배치
  박싱 파일명은 <CATEGORY>__<샘플ID>__<원본파일>.jpg 이고,
  원본 데이터는 <배치>/<샘플ID>/images/<원본파일> 구조다.

  주의 — 샘플ID는 유일하지 않다. 20개가 두 배치에 함께 있고
  (overlap_1_03-22-23_BSK46 은 공식 val, overlap_1_03-22-23_Fe410 은 공식 train),
  박싱 1,031장 중 14장이 여기 걸린다. 샘플ID만으로 이으면 os.listdir 순서에 따라
  결과가 달라져, 같은 코드가 Windows 에서 210장 파드에서 224장을 냈다(둘 다 틀렸다).
  원본 파일명이 실제로 있는 배치를 골라야 217장으로 확정된다.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # 로컬 콘솔이 cp949라 한글·기호가 깨진다

ROOT = Path(__file__).resolve().parents[1]


def sample_to_batches(data_root: Path) -> dict:
    """샘플ID -> 그 ID를 가진 배치 목록.

    샘플ID는 유일하지 않다. 2026-09-18 확인 — 20개가 두 배치에 함께 있다
    (overlap_1_03-22-23_BSK46 은 공식 val, overlap_1_03-22-23_Fe410 은 공식 train).
    그래서 샘플ID 하나를 배치 하나에 덮어쓰기로 잇는 방식은 os.listdir 순서에 따라
    결과가 달라진다. 실제로 같은 코드가 Windows 에서 val 210장, 파드에서 224장을 냈다.
    아래 resolve_batch 가 원본 파일명까지 보고 확정한다.
    """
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
    """후보가 여럿이면 원본 파일이 실제로 있는 배치를 고른다. 그래도 남으면 실패시킨다."""
    if len(cands) == 1:
        return cands[0]
    hits = [b for b in cands if (data_root / b / sample / "images" / filename).exists()]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit(
        f"샘플 {sample}/{filename} 의 배치를 특정하지 못했다 (후보 {cands}, 파일 존재 {hits}). "
        "배치를 못 정하면 공식 분할 소속도 못 정하므로 진행하지 않는다."
    )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zip", type=Path, required=True)
    p.add_argument("--data-root", type=Path, required=True, help="manifest.csv 가 있는 원본 데이터 폴더")
    p.add_argument("--split-file", type=Path, default=ROOT.parent / "splits/v2_661717_s42.json")
    p.add_argument("--out", type=Path, default=ROOT / "data")
    p.add_argument("--extract-to", type=Path)
    args = p.parse_args()

    z = zipfile.ZipFile(args.zip)
    fdef = json.loads(z.read("folds.json"))
    folds, batch_of_fold = fdef["folds"], fdef["batch_of_fold"]
    split = json.loads(args.split_file.read_text(encoding="utf-8"))
    part_of = {b: part for part in ("train", "val", "test") for b in split["splits"][part]}

    print(f"박싱 이미지 {sum(len(f) for f in folds)}장 · 조각 {len(folds)}개 · 배치 {len(batch_of_fold)}개")
    print(f"조각별 이미지 수 {[len(f) for f in folds]}")

    for i in range(len(folds)):
        for j in range(i + 1, len(folds)):
            dup = set(folds[i]) & set(folds[j])
            if dup:
                raise SystemExit(f"조각 {i}와 {j}가 {len(dup)}장 겹친다 — 이 분할로는 실험할 수 없다 (BR-02)")
    print("조각 간 교집합 0건 — BR-02 통과")

    unknown = [b for b in batch_of_fold if b not in part_of]
    if unknown:
        raise SystemExit(f"공식 분할에 없는 배치 {len(unknown)}개: {unknown[:5]}")
    counts = Counter(part_of[b] for b in batch_of_fold)
    print(f"\n배치 대조 — train {counts['train']} · val {counts['val']} · test {counts['test']}")
    if counts["test"]:
        raise SystemExit("시험셋 배치가 섞여 있다 — 7단계까지 열지 않는다")
    print("시험셋 오염 0건")

    s2b = sample_to_batches(args.data_root)
    ambiguous = sum(1 for v in s2b.values() if len(v) > 1)
    print(f"\n샘플ID {len(s2b)}개 · 두 배치 이상에 걸친 것 {ambiguous}개 (파일명으로 확정한다)")

    fold_of = {img: i for i, f in enumerate(folds) for img in f}

    records, missing, resolved = [], [], 0
    for img, fold in sorted(fold_of.items()):
        _, sample, filename = img.split("/")[-1].split("__")
        cands = s2b.get(sample)
        if not cands:
            missing.append(sample)
            continue
        if len(cands) > 1:
            resolved += 1
        batch = resolve_batch(args.data_root, cands, sample, filename)
        records.append({
            "image": img,
            "fold": fold,
            "batch": batch,
            "category": img.split("/")[-1].split("__")[0],
            "official_part": part_of.get(batch, "?"),
        })
    if missing:
        raise SystemExit(f"샘플ID를 배치에 잇지 못한 이미지 {len(missing)}장: {missing[:5]}")
    print(f"중복 샘플ID에 걸린 박싱 이미지 {resolved}장 — 원본 파일명으로 전부 확정")

    common = [r for r in records if r["official_part"] == "val"]
    by_part = Counter(r["official_part"] for r in records)
    by_fold = Counter(r["fold"] for r in common)
    by_cls = Counter(r["category"] for r in common)

    print(f"\n이미지 대조 — {dict(by_part)}")
    print(f"\n축 1 공통 평가셋 = 박싱 ∩ 공식 val = {len(common)}장")
    print(f"  정상 {by_cls.get('Good', 0)}장 · 결함 {len(common) - by_cls.get('Good', 0)}장")
    print(f"  조각별 {dict(sorted(by_fold.items()))}")
    for k, v in by_cls.most_common():
        print(f"   {k:<28} {v:>3}")

    args.out.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_zip": str(args.zip),
        "split_file": str(args.split_file),
        "folds": {"k": len(folds), "sizes": [len(f) for f in folds]},
        "batch_match": dict(counts),
        "image_match": dict(by_part),
        "common_eval_size": len(common),
        "common_eval_by_fold": dict(sorted(by_fold.items())),
        "common_eval_by_class": dict(by_cls),
        "records": records,
    }
    dest = args.out / "boxing_index.json"
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {dest}")

    if args.extract_to:
        args.extract_to.mkdir(parents=True, exist_ok=True)
        z.extractall(args.extract_to)
        print(f"압축 해제: {args.extract_to}")


if __name__ == "__main__":
    main()
