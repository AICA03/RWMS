"""분할 파일대로 ultralytics 분류 학습 폴더를 만든다. 원본은 복사하지 않고 심볼릭 링크만 건다.

폴더 구조: <prepared_root>/<분할 파일 이름>/{train,val,test}/<클래스>/<배치>__<샘플>__<파일>.jpg
평가와 교란 요인 분석에 쓸 index.csv를 함께 남긴다.
이미 만든 폴더는 지우지 않는다 — /data는 팀 공용이다.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path

from config import load_config, prepared_dir

ROOT = Path(__file__).resolve().parent.parent
PARTS = ("train", "val", "test")
# ultralytics는 학습이 끝나면 데이터 폴더에 'test'가 있을 때 그것으로 마지막 평가를 돌린다.
# 시험셋은 7단계에서 한 번만 열기로 했으므로, 학습기가 찾지 못하는 이름으로 둔다.
PART_DIR = {"train": "train", "val": "val", "test": "holdout_test"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    cfg = load_config(parser.parse_args().config)
    data = cfg["data"]
    root = Path(data["root"])
    split_path = ROOT / data["split"]["file"]
    split = json.loads(split_path.read_text(encoding="utf-8"))
    if sha256(root / data["manifest"]) != split["manifest_sha256"]:
        raise SystemExit("manifest가 분할 파일을 만들 때와 다르다 — 분할을 새로 만들어야 한다")

    out = prepared_dir(cfg)
    split_sha = sha256(split_path)
    marker = out / "split_sha256.txt"
    if marker.exists():
        if marker.read_text().strip() == split_sha:
            print(f"이미 준비됨: {out}")
            return
        raise SystemExit(f"{out}은 다른 분할 파일로 만들어졌다 — 분할 파일 이름을 바꿔라 (지우지 않는다)")
    if out.exists():
        raise SystemExit(f"{out}이 표시 파일 없이 있다 — 직접 확인이 필요하다 (지우지 않는다)")

    bad_lines = []
    bad_list = (data.get("exclude") or {}).get("bad_images_list")
    if bad_list and Path(bad_list).exists():
        # 목록 형식: "<경로>\t<오류 내용>" — 첫 칸만 경로다
        bad_lines = [line.split()[0] for line in Path(bad_list).read_text(encoding="utf-8").splitlines() if line.strip()]

    # 통째로 빼는 클래스. 2026-09-23 팀 결정으로 Warping을 뺀 9클래스 실험을 돌린다.
    dropped_classes = set((data.get("exclude") or {}).get("classes") or [])

    part_of = {batch: part for part in PARTS for batch in split["splits"][part]}
    tmp = out.with_name(f"{out.name}.partial-{int(time.time())}")  # 실패해도 다음 실행과 겹치지 않게
    rows, skipped, no_images, unassigned = [], Counter(), 0, 0
    dropped = Counter()
    with open(root / data["manifest"], encoding="utf-8-sig", newline="") as f:
        for rec in csv.DictReader(f):
            part = part_of.get(rec["DIRECTORY"])
            if part is None:
                unassigned += 1  # 학습량 축소 분할에서 제외된 배치
                continue
            img_dir = root / rec["SUBDIRS"] / "images"
            if not img_dir.is_dir():
                no_images += 1
                continue
            if rec["CATEGORY"] in dropped_classes:
                # 분할 파일과 대조하려면 뺀 장수를 세어 둬야 한다. 분할 파일의 총계는
                # 손상 이미지도 센 값이므로 여기서도 거르지 않고 전부 센다
                dropped[part] += sum(1 for _ in img_dir.glob("*.jpg"))
                continue
            sample = Path(rec["SUBDIRS"]).name
            dst_dir = tmp / PART_DIR[part] / rec["CATEGORY"]
            dst_dir.mkdir(parents=True, exist_ok=True)
            for img in sorted(img_dir.glob("*.jpg")):
                if any(str(img).endswith(bad) for bad in bad_lines):
                    skipped[part] += 1
                    continue
                name = f"{rec['DIRECTORY']}__{sample}__{img.name}"
                os.symlink(img, dst_dir / name)
                rows.append(
                    {
                        "part": part,
                        "path": str(out / PART_DIR[part] / rec["CATEGORY"] / name),
                        "class": rec["CATEGORY"],
                        "directory": rec["DIRECTORY"],
                        "sample": sample,
                        "weld_type": rec["WELD_TYPE"],
                        "steel_type": rec["STEEL_TYPE"],
                        "thickness_mm": rec["THICKNESS_MM"],
                    }
                )

    counts = Counter(r["part"] for r in rows)
    for part in PARTS:
        expected = split["totals"][part]["images"] - skipped[part] - dropped[part]
        if counts[part] != expected:
            raise SystemExit(f"{part} 이미지 수가 분할 파일과 다르다: {counts[part]} != {expected} (서버 데이터 확인 필요)")
    with open(tmp / "index.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (tmp / "split_sha256.txt").write_text(split_sha)
    tmp.rename(out)
    print(
        f"준비 완료: {out} | "
        + " · ".join(f"{p} {counts[p]}" for p in PARTS)
        + f" | 제외: 손상 이미지 {sum(skipped.values())}장, 이미지 없는 샘플 {no_images}개, 미배정 샘플 {unassigned}개"
        + (f", 제외 클래스 {sorted(dropped_classes)} {sum(dropped.values())}장" if dropped_classes else "")
    )


if __name__ == "__main__":
    main()
