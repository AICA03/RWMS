"""노하우 입력·저장(FR-09). RAG는 defect_codes 배열로 1차 필터 후 embedding으로
2차 검색한다(설계서 3.7) — 이번엔 1차 필터까지만 다룬다.

`embedding`은 아직 안 채운다. `intfloat/multilingual-e5-base` 연결은 TODO —
실제로 쓰게 되면 `app/services/report_agent.py`가 검색할 때 붙인다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import Knowhow
from app.schemas.knowhow import KnowhowCreate, KnowhowOut

router = APIRouter(prefix="/api/knowhow", tags=["knowhow"])


@router.post("", response_model=KnowhowOut, status_code=status.HTTP_201_CREATED)
def create_knowhow(
    payload: KnowhowCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Knowhow:
    knowhow = Knowhow(
        author_id=who.user.user_id,
        title=payload.title,
        content=payload.content,
        conditions=payload.conditions,
        defect_codes=payload.defect_codes,
    )
    db.add(knowhow)
    db.commit()
    db.refresh(knowhow)
    return knowhow


@router.get("", response_model=list[KnowhowOut])
def list_knowhow(
    db: DbDep,
    _who: Annotated[CurrentUser, Depends(current_user)],
    defect_code: str | None = None,
) -> list[Knowhow]:
    stmt = select(Knowhow).order_by(Knowhow.created_at.desc())
    if defect_code is not None:
        stmt = stmt.where(Knowhow.defect_codes.overlap([defect_code]))
    return list(db.scalars(stmt))
