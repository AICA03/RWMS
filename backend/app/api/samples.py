"""샘플 조회(FR-01). weld_sample은 원본 데이터라 판정과 달리 공정 스코핑이
없다 — 로그인 여부만 확인한다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import WeldSample
from app.schemas.samples import SampleOut

router = APIRouter(prefix="/api/samples", tags=["samples"])


@router.get("", response_model=list[SampleOut])
def list_samples(
    db: DbDep,
    _who: Annotated[CurrentUser, Depends(current_user)],
    limit: int = 50,
    offset: int = 0,
) -> list[WeldSample]:
    stmt = select(WeldSample).order_by(WeldSample.sample_id).offset(offset).limit(min(limit, 200))
    return list(db.scalars(stmt))
