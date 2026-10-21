"""노하우 입력·저장(FR-09). RAG는 defect_codes 배열로 1차 필터 후 embedding으로
2차 검색한다(설계서 3.7) — 이번엔 1차 필터까지만 다룬다.

`embedding`은 아직 안 채운다. `intfloat/multilingual-e5-base` 연결은 TODO —
실제로 쓰게 되면 `app/services/report_agent.py`가 검색할 때 붙인다.

수정·삭제(FR-07, 10-21)는 **본인 글 또는 관리자**만 — 최종 HTML 의 `canEditK` 와 같다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import AppUser, Knowhow
from app.schemas.knowhow import KnowhowCreate, KnowhowOut, KnowhowUpdate

router = APIRouter(prefix="/api/knowhow", tags=["knowhow"])


def _to_out(k: Knowhow, author_name: str) -> KnowhowOut:
    return KnowhowOut(
        knowhow_id=k.knowhow_id,
        author_id=k.author_id,
        author_name=author_name,
        title=k.title,
        content=k.content,
        conditions=k.conditions,
        defect_codes=k.defect_codes,
        created_at=k.created_at,
    )


def _editable(db: DbDep, knowhow_id: int, who: CurrentUser) -> Knowhow:
    """있는 글이고, 본인 글이거나 관리자여야 한다. 404 → 403 순서로 본다."""
    knowhow = db.get(Knowhow, knowhow_id)
    if knowhow is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "현장 지식을 찾을 수 없습니다")
    if not who.principal.is_manager and knowhow.author_id != who.user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "본인 글만 고칠 수 있습니다")
    return knowhow


@router.post("", response_model=KnowhowOut, status_code=status.HTTP_201_CREATED)
def create_knowhow(
    payload: KnowhowCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> KnowhowOut:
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
    return _to_out(knowhow, who.user.name)


@router.get("", response_model=list[KnowhowOut])
def list_knowhow(
    db: DbDep,
    _who: Annotated[CurrentUser, Depends(current_user)],
    defect_code: str | None = None,
) -> list[KnowhowOut]:
    stmt = (
        select(Knowhow, AppUser.name)
        .join(AppUser, AppUser.user_id == Knowhow.author_id)
        .order_by(Knowhow.created_at.desc())
    )
    if defect_code is not None:
        stmt = stmt.where(Knowhow.defect_codes.overlap([defect_code]))
    return [_to_out(k, name) for k, name in db.execute(stmt).all()]


@router.patch("/{knowhow_id}", response_model=KnowhowOut)
def update_knowhow(
    knowhow_id: int,
    payload: KnowhowUpdate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> KnowhowOut:
    knowhow = _editable(db, knowhow_id, who)
    knowhow.title = payload.title
    knowhow.content = payload.content
    knowhow.conditions = payload.conditions
    knowhow.defect_codes = payload.defect_codes
    db.commit()
    db.refresh(knowhow)
    author = db.get(AppUser, knowhow.author_id)
    return _to_out(knowhow, author.name if author else "")


@router.delete("/{knowhow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowhow(
    knowhow_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Response:
    knowhow = _editable(db, knowhow_id, who)
    db.delete(knowhow)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
