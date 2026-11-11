"""부품 → 좌우(RH/LH) 표 (11-10, 소민 14절 R2). 공정 = RH·LH 이고 판정의 공정은 부품 side 로 정한다.

표는 `app/services/part_side.csv`(이 파일 옆 — 루트 .gitignore 의 `data/` 에 안 걸리는 자리)(part_no, side) — 김대호 v8 데이터 패키지(노션 11/6 📦) `part_groups_v8.csv` 의
`side` 열을 뽑은 것. RH = 대호 아이폰13(4차~) + 성우 13 Pro(2·3차), 나머지·폐기장 = LH. 새 차수가 그룹핑되면
그 그룹표로 이 파일을 다시 뽑는다 (`scripts/update_part_side.py`).

현장 샘플의 `sample_id` 는 `field/<part_no>` 다 (scripts/load_field.py). Intel 샘플에는 side 가 없다.
"""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import FIELD_PREFIX
from app.db.models import Process

SIDES = ("RH", "LH")
UPLOAD_PREFIX = "up-"  # Drive 수신함으로 들어온 부품 번호의 머리 (`up-rh-20261111-130501`)
TABLE = Path(__file__).resolve().parent / "part_side.csv"


@lru_cache(maxsize=1)
def table() -> dict[str, str]:
    with open(TABLE, encoding="utf-8") as f:
        return {r["part_no"]: r["side"] for r in csv.DictReader(f)}


def part_no_of(sample_id: str) -> str | None:
    """`field/<part_no>` → part_no. 현장 샘플이 아니면 None."""
    if not sample_id.startswith(FIELD_PREFIX):
        return None
    return sample_id[len(FIELD_PREFIX) :]


def side_of(sample_id: str) -> str | None:
    """샘플의 좌우. 현장 샘플이 아니거나 표에 없는 부품이면 None.

    Drive 수신함으로 들어온 부품(`up-rh-…` · `up-lh-…`, services/drive_inbox.py)은 부품표에 없다 —
    올린 폴더(RH·LH)가 곧 좌우라 부품 이름에서 읽는다 (11-11)."""
    part = part_no_of(sample_id)
    if not part:
        return None
    for side in SIDES:
        if part.startswith(f"{UPLOAD_PREFIX}{side.lower()}-"):
            return side
    return table().get(part)


def process_codes(db: Session) -> dict[int, str]:
    """process_id → code (RH·LH). 2행이라 요청마다 읽어도 된다."""
    return dict(db.execute(select(Process.process_id, Process.code)).all())


def process_id_for(db: Session, sample_id: str, given: int | None) -> int:
    """판정이 들어갈 공정 (R2). 현장 샘플은 부품 side 로 정하고 `given` 은 무시한다. side 가 없는
    샘플(Intel)만 `given` 을 쓴다. 표에 없는 현장 부품·공정 없음·Intel 에 given 없음 → ValueError."""
    side = side_of(sample_id)
    if side is not None:
        pid = db.scalar(select(Process.process_id).where(Process.code == side))
        if pid is None:
            raise ValueError(f"공정 {side} 가 없습니다. scripts/seed.py 를 먼저 돌립니다")
        return pid
    if part_no_of(sample_id) is not None:
        raise ValueError(f"부품표에 없는 부품입니다: {part_no_of(sample_id)}")
    if given is None:
        raise ValueError("side 가 없는 샘플은 process_id 가 필요합니다")
    return given
