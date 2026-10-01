"""Intel 데이터셋 적재. manifest.csv 한 행이 weld_sample 한 행이 된다.

  python scripts/load_intel.py                     # 전체
  python scripts/load_intel.py --limit 50          # 맛보기
  python scripts/load_intel.py --split-file <경로> # 배치 단위 분할 적용

WELD_DATA_ROOT 환경변수로 원본 위치를 받는다 (.env.example 참조).
**원본은 읽기만 한다.**

분할에 대해 — manifest.csv의 SPLIT(TRAIN 576 / VAL 1732 / TEST 1732)은
비지도용이라 지도학습에 부적합하다. 팀이 만든 배치 단위 분할 파일이 있으면
`--split-file`로 넘긴다. 없으면 원본 SPLIT을 그대로 넣되 경고한다 (BR-02).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402

from app.db.models import Inspection, WeldSample  # noqa: E402
from app.db.session import SessionLocal, create_all  # noqa: E402

IMAGE_EXT = {".jpg", ".jpeg", ".png"}


def _num(v: str | None):
    """빈 칸과 숫자 아닌 값을 NULL로 돌린다."""
    if v is None:
        return None
    v = v.strip()
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _media(root: Path, subdirs: str) -> tuple[list[str], str | None, str | None]:
    """샘플 디렉터리를 훑어 이미지·오디오·센서 경로를 찾는다.

    이미지는 파일명 순으로 정렬한다. **그 순서가 촬영 각도 순번(0~4)이다.**
    경로는 WELD_DATA_ROOT 기준 상대경로로 저장한다. 팀원마다 절대경로가
    달라서다.
    """
    d = root / subdirs
    if not d.is_dir():
        return [], None, None

    images = (
        sorted(
            p.relative_to(root).as_posix()
            for p in (d / "images").iterdir()
            if p.suffix.lower() in IMAGE_EXT
        )
        if (d / "images").is_dir()
        else []
    )

    audio = next((p.relative_to(root).as_posix() for p in d.glob("*.flac")), None)
    sensor = next((p.relative_to(root).as_posix() for p in d.glob("*.csv")), None)
    return images, audio, sensor


def load(root: Path, manifest: Path, split_file: Path | None, limit: int | None) -> None:
    create_all()

    # 배치 -> 분할. 파일이 있으면 원본 SPLIT 대신 이걸 쓴다.
    batch_split: dict[str, str] = {}
    if split_file:
        data = json.loads(split_file.read_text(encoding="utf-8"))

        # 팀 분할 파일은 목록을 "splits" 아래에 둔다. 최상위에 바로 두는
        # 형태도 받는다.
        buckets = data.get("splits", data)
        for name in ("train", "val", "test"):
            for b in buckets.get(name, []):
                batch_split[b] = name.upper()
        if not batch_split:
            sys.exit(
                f"분할 파일에서 train/val/test 목록을 못 찾았다: {split_file}\n"
                '  기대하는 형태: {"splits": {"train": [...], "val": [...], "test": [...]}}'
            )

        # BR-02 — 배치 단위가 아니면 쓰면 안 된다.
        by = data.get("by")
        if by and by != "DIRECTORY":
            sys.exit(f"분할 단위가 DIRECTORY 가 아니다 (by={by}). BR-02 위반이라 중단한다.")

        print(f"분할 파일: {split_file.name}")
        print(f"  배치 {len(batch_split)}개 · 단위 {by or '(표기 없음)'} · 시드 {data.get('seed')}")
        if v := data.get("validation"):
            print(f"  파일 자체 검증: {v}")

    rows = list(csv.DictReader(manifest.open(encoding="utf-8")))
    if limit:
        rows = rows[:limit]

    no_media = 0
    objs = []
    for r in rows:
        subdirs = r["SUBDIRS"].strip()
        batch_id = r["DIRECTORY"].strip()
        images, audio, sensor = _media(root, subdirs)
        if not images and not audio and not sensor:
            no_media += 1

        objs.append(
            WeldSample(
                sample_id=subdirs,
                batch_id=batch_id,
                category=r["CATEGORY"].strip() or None,
                split=batch_split.get(batch_id, r["SPLIT"].strip() or None),
                current_a=_num(r.get("CURRENT_A")),
                voltage_v=_num(r.get("VOLTAGE_V")),
                gas_bar=_num(r.get("GAS_BAR")),
                robot_speed_cpm=_num(r.get("ROBOT_SPEED_CPM")),
                weld_type=(r.get("WELD_TYPE") or "").strip() or None,
                steel_type=(r.get("STEEL_TYPE") or "").strip() or None,
                thickness_mm=_num(r.get("THICKNESS_MM")),
                image_paths=images,
                audio_path=audio,
                sensor_path=sensor,
            )
        )

    with SessionLocal() as s:
        # 판정이 weld_sample 을 참조하므로 그냥 지우면 FK 에서 막힌다.
        # 재적재는 판정이 없을 때만 허용한다.
        n_insp = s.scalar(select(func.count()).select_from(Inspection))
        if n_insp:
            sys.exit(
                f"판정이 {n_insp}건 있어 재적재하지 않는다. "
                "스키마를 다시 만들려면 scripts/seed.py --reset 을 쓴다."
            )
        s.query(WeldSample).delete()  # 원본은 읽기 전용이라 통째로 다시 넣는다
        s.bulk_save_objects(objs)
        s.commit()

        total = s.scalar(select(func.count()).select_from(WeldSample))
        batches = s.scalar(select(func.count(func.distinct(WeldSample.batch_id))))
        by_split = s.execute(
            select(WeldSample.split, func.count()).group_by(WeldSample.split)
        ).all()
        unassigned = s.scalar(
            select(func.count()).select_from(WeldSample).where(WeldSample.split.is_(None))
        )
        # BR-02 — 한 배치가 여러 분할에 걸치면 누수다. 경고로 끝내지 않고 센다.
        straddling = (
            s.execute(
                select(WeldSample.batch_id)
                .group_by(WeldSample.batch_id)
                .having(func.count(func.distinct(WeldSample.split)) > 1)
            )
            .scalars()
            .all()
        )

    print(f"\n적재 완료: 샘플 {total}행 / 배치 {batches}개")
    print(f"  분할: {dict(by_split)}")
    if unassigned:
        print(f"  [주의] 분할이 안 정해진 샘플 {unassigned}건")
    if no_media:
        print(f"  [주의] 미디어를 하나도 못 찾은 샘플 {no_media}건")

    print(f"\n  BR-02 배치 교집합 검사: 여러 분할에 걸친 배치 {len(straddling)}개")
    if straddling:
        for b in straddling[:3]:
            print(f"    {b}")
        if len(straddling) > 3:
            print(f"    … 외 {len(straddling) - 3}개")
        if split_file:
            print("  [경고] 분할 파일을 넣었는데도 배치가 걸쳐 있다. 파일을 확인한다.")
        else:
            print("  [경고] 원본 SPLIT 은 비지도용이라 배치를 고려하지 않는다.")
            print("         지도학습에 쓰려면 --split-file 로 배치 단위 분할을 넘긴다.")
    else:
        print("  통과 — 세 집합의 배치 교집합이 비어 있다.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--root",
        default=os.getenv("WELD_DATA_ROOT"),
        help="Intel 데이터셋 루트. 기본값은 WELD_DATA_ROOT",
    )
    ap.add_argument(
        "--split-file",
        type=Path,
        default=None,
        help='{"train":[batch...],"val":[...],"test":[...]} 형식',
    )
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()

    if not a.root:
        sys.exit("WELD_DATA_ROOT가 비어 있다. .env를 채우거나 --root를 넘긴다.")
    root = Path(a.root)
    manifest = root / "manifest.csv"
    if not manifest.is_file():
        sys.exit(f"manifest.csv가 없다: {manifest}")

    load(root, manifest, a.split_file, a.limit)
