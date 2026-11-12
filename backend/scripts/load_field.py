"""현장 사진 적재 (10-30 팀 결정 "현장 사진 추가"). dataset_vN 매니페스트 한 행이 weld_sample 한 행이 된다.

  python scripts/load_field.py --root "$FIELD_DATA_ROOT"              # val 분할 (기본)
  python scripts/load_field.py --root "$FIELD_DATA_ROOT" --split train
  python scripts/load_field.py --clear                                 # 현장 샘플만 삭제

`--root` 는 `ml/field_dataset` 의 dataset_vN 묶음 구성이다 — `<root>/<split>/images/*.jpg` 와
`<root>/<split>_manifest.csv`(또는 `<root>/<split>/manifest.csv`). 사진은 라벨러 크롭(4:3)
**원본 해상도 그대로**(매니페스트 `out_w`·`out_h`)이고 백엔드가 판정할 때 800×800 으로 왜곡 리사이즈한다
(`services/ml_bridge.py` field 체인, `BBOX_WEIGHTS` 없이). 긴 변을 줄여 둔 학습용 사본(예: `ds_v5/crop`,
max_side 800)을 넣으면 리샘플이 한 번 더 들어가 판정 확률이 달라지므로 **크기가 매니페스트와 다르면 거부한다**
(11-02, galaxy5-81 판정 불일치 원인). 원본 사진을 쓰려면 `BBOX_WEIGHTS` 를 주고 이 스크립트 대신 원본 폴더
매니페스트를 만들어 넣는다 — 지금은 범위 밖.

- `sample_id` 와 `image_paths` 는 `field/` 로 시작한다 (`app.config.FIELD_PREFIX`). 이 접두사로
  Intel 샘플과 구분하고 사진 경로를 `FIELD_DATA_ROOT` 아래에서 찾는다.
- `batch_id` 는 매니페스트의 `part_no`(부품) 다 — 현장 데이터의 분할 단위 (BR-02).
- `category` 는 한글 라벨을 Intel 표기명(`judgement.DEFECT_CODES` 의 키)으로 옮긴 값이다.
  `MODEL_STUB=category` 더미와 스트림 정상 끼우기(`demo_order`)가 이 값을 본다. 보조 라벨(label2)은 싣지 않는다.
- **test 분할은 봉인이라 적재하지 않는다** (시험셋 1회 사용 약속).
- `--grouped-only`(11-12) 는 5장이 다 있는 부품만 넣고, `--append` 는 기존 현장 샘플을 지우지 않고 더한다 —
  `--split val` 뒤에 `--split train --append` 로 두 분할을 같이 올릴 때 쓴다.
- `--allow-resized`(11-12) 는 위 크기 검사를 건너뛴다. 원본 해상도 묶음이 없는 서버에서 화면을 채울 때만 쓴다 —
  그 사진으로 낸 판정은 원본과 확률이 다르므로 성능 근거로 쓰지 않는다.
- Intel 적재(`load_intel.py`)는 weld_sample 을 통째로 비우므로 **Intel 을 먼저, 현장을 나중에** 적재한다.
  이 스크립트는 `field/` 행만 지우고 다시 넣는다.
- **현장 사진은 깃·공개 URL 에 올리지 않는다** (BR-01). 서버 PC 로컬 폴더만 가리킨다.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func, select  # noqa: E402

from app.config import FIELD_PREFIX  # noqa: E402
from app.db.models import Inspection, WeldSample  # noqa: E402
from app.db.session import SessionLocal, create_all  # noqa: E402

# 라벨링 도구(label.html)의 한글 라벨 → 표기명. 현장 모델 8클래스와 같은 집합이다.
LABEL_TO_CATEGORY = {
    "정상": "Good",
    "기공": "Porosity",
    "오버랩": "Overlap",
    "과볼록": "Excessive_Convexity",
    "용락": "Burnthrough",
    "크레이터 크랙": "Crater_Cracks",
    "작업 누락": "Missing_Weld",
    "편용접": "Off_Weld",
}
SPLITS = ("train", "val")  # test 는 봉인 — 받지 않는다
SET_SIZE = 5  # 제품 1개 = 비드 사진 5장
UPLOAD_SPLIT = (
    "UPLOAD"  # Drive 수신함으로 들어온 샘플 (services/drive_inbox.py) — 여기서 지우지 않는다
)


def find_manifest(root: Path, split: str) -> Path:
    for cand in (root / f"{split}_manifest.csv", root / split / "manifest.csv"):
        if cand.is_file():
            return cand
    sys.exit(
        f"매니페스트가 없다: {root / f'{split}_manifest.csv'} 또는 {root / split / 'manifest.csv'}"
    )


def rows_from_manifest(manifest: Path, split: str) -> list[dict]:
    """매니페스트 → WeldSample 생성 인자. 라벨이 표에 없으면 중단한다 (조용히 None 으로 두지 않는다)."""
    if split not in SPLITS:
        sys.exit(f"분할은 {'/'.join(SPLITS)} 만 받는다 (test 는 봉인): {split}")
    # 제품 1개 = 비드 사진 5장이 한 세트(10-28 결정, API_REQUESTS.md 11절). 매니페스트의 part_no 가 제품이고
    # 같은 part_no 의 행이 파일 순서(촬영 순)대로 비드 1~5 다. part_no 가 없는 행은 낱장이 한 세트.
    groups: dict[str, dict] = {}
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            label = r["label"].strip()
            if label not in LABEL_TO_CATEGORY:
                sys.exit(
                    f"모르는 라벨 {label!r} ({r['file']}). LABEL_TO_CATEGORY 에 추가한 뒤 다시 돌린다"
                )
            file = r["file"].strip()
            part = r.get("part_no", "").strip() or Path(file).stem
            g = groups.setdefault(
                part,
                dict(
                    sample_id=f"{FIELD_PREFIX}{part}",
                    batch_id=part,
                    category="Good",
                    split=split.upper(),
                    image_paths=[],
                ),
            )
            g["image_paths"].append(f"{FIELD_PREFIX}{split}/images/{file}")
            # 세트 라벨: 비드 하나라도 결함이면 그 결함(첫 결함). 더미 모델 힌트·시연 순서 섞기에만 쓴다
            if g["category"] == "Good" and label != "정상":
                g["category"] = LABEL_TO_CATEGORY[label]
    return list(groups.values())


def check_image_sizes(root: Path, manifest: Path, split: str) -> None:
    """사진 크기가 매니페스트 `out_w`·`out_h` 와 다르면 중단한다 — 규격(원본 해상도 크롭) 사본만 받는다.
    JPEG 인코더(Pillow 버전) 차이는 크기를 바꾸지 않으므로 해시가 아니라 크기로 본다."""
    from PIL import Image

    bad: list[str] = []
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"out_w", "out_h"} <= set(reader.fieldnames or []):
            return  # 크기 열이 없는 옛 형식은 검사하지 않는다
        for r in reader:
            p = root / split / "images" / r["file"].strip()
            if not p.is_file():
                continue
            with Image.open(p) as im:
                if im.size != (int(r["out_w"]), int(r["out_h"])):
                    bad.append(
                        f"{r['file']} {im.size[0]}x{im.size[1]} (매니페스트 {r['out_w']}x{r['out_h']})"
                    )
    if bad:
        sys.exit(
            f"사진 크기가 매니페스트와 다른 파일 {len(bad)}건 (예: {bad[0]}). 긴 변을 줄인 학습용 사본이 아닌지"
            " 확인한다 — 원본에서 manifests_vN 으로 다시 만든 dataset_vN(rebuild_from_manifests.py) 을 넣는다"
        )


def clear() -> None:
    """이 스크립트가 넣은 현장 샘플만 지운다. Drive 수신함으로 들어온 샘플(`split = 'UPLOAD'`)은 건드리지 않는다."""
    loaded = WeldSample.sample_id.like(f"{FIELD_PREFIX}%") & WeldSample.split.is_distinct_from(
        UPLOAD_SPLIT
    )
    with SessionLocal() as s:
        n_insp = s.scalar(
            select(func.count())
            .select_from(Inspection)
            .join(WeldSample, WeldSample.sample_id == Inspection.sample_id)
            .where(loaded)
        )
        if n_insp:
            sys.exit(
                f"현장 샘플을 참조하는 판정이 {n_insp}건 있어 지우지 않는다. 판정을 먼저 정리한다"
            )
        n = s.execute(delete(WeldSample).where(loaded)).rowcount
        s.commit()
    print(f"현장 샘플 {n}행 삭제")


def load(
    root: Path,
    split: str,
    allow_resized: bool = False,
    grouped_only: bool = False,
    append: bool = False,
) -> None:
    create_all()
    manifest = find_manifest(root, split)
    rows = rows_from_manifest(manifest, split)
    if grouped_only:
        n_all = len(rows)
        rows = [r for r in rows if len(r["image_paths"]) == SET_SIZE]
        print(
            f"--grouped-only: {SET_SIZE}장이 다 있는 부품 {len(rows)}개만 넣는다 (나머지 {n_all - len(rows)}개 제외)"
        )
    missing = [
        r["image_paths"][0]
        for r in rows
        if not (root / r["image_paths"][0][len(FIELD_PREFIX) :]).is_file()
    ]
    if missing:
        sys.exit(f"사진 파일이 없는 행 {len(missing)}건 (예: {missing[0]}). --root 를 확인한다")
    if allow_resized:
        print(
            "⚠ --allow-resized: 사진 크기를 검사하지 않는다. 줄인 사본이면 판정 확률이 원본과 다르다 (화면 채우기용)"
        )
    else:
        check_image_sizes(root, manifest, split)

    if not append:
        clear()
    with SessionLocal() as s:
        if append:  # 이미 있는 부품은 그대로 둔다
            have = set(s.scalars(select(WeldSample.sample_id)))
            rows = [r for r in rows if r["sample_id"] not in have]
        s.bulk_save_objects([WeldSample(**r) for r in rows])
        s.commit()
        total = s.scalar(
            select(func.count())
            .select_from(WeldSample)
            .where(WeldSample.sample_id.like(f"{FIELD_PREFIX}%"))
        )
        by_cat = s.execute(
            select(WeldSample.category, func.count())
            .where(WeldSample.sample_id.like(f"{FIELD_PREFIX}%"))
            .group_by(WeldSample.category)
        ).all()
        parts = s.scalar(
            select(func.count(func.distinct(WeldSample.batch_id))).where(
                WeldSample.sample_id.like(f"{FIELD_PREFIX}%")
            )
        )
    print(
        f"적재 완료: 현장 샘플 {total}행 / 부품 {parts}개 / 분할 {split.upper()} / 매니페스트 {manifest}"
    )
    print(f"  라벨: {dict(sorted(by_cat))}")
    print("  서버 .env 의 FIELD_DATA_ROOT 가 이 --root 와 같아야 사진이 보인다")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--root",
        default=os.getenv("FIELD_DATA_ROOT"),
        help="dataset_vN 폴더. 기본값은 FIELD_DATA_ROOT",
    )
    ap.add_argument("--split", default="val", choices=SPLITS)
    ap.add_argument("--clear", action="store_true", help="현장 샘플만 삭제")
    ap.add_argument(
        "--grouped-only",
        action="store_true",
        help="5장이 다 있는 부품(그룹핑된 것)만 넣는다. 낱장·불완전 세트는 뺀다",
    )
    ap.add_argument(
        "--append",
        action="store_true",
        help="기존 현장 샘플을 지우지 않고 더한다 (val 다음 train 을 넣을 때)",
    )
    ap.add_argument(
        "--allow-resized",
        action="store_true",
        help="사진 크기 검사를 건너뛴다. 긴 변을 줄인 사본뿐일 때 화면을 채우려고 쓴다. 판정 확률은 원본과 다르다",
    )
    a = ap.parse_args()
    if a.clear:
        clear()
        sys.exit(0)
    if not a.root:
        sys.exit("FIELD_DATA_ROOT 가 비어 있다. .env 를 채우거나 --root 를 넘긴다.")
    load(Path(a.root), a.split, a.allow_resized, a.grouped_only, a.append)
