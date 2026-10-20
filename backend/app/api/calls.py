"""관리자 호출(FR-27). 판정/TASK 알림과는 별개 기능 — 대상 작업 없이도
호출할 수 있다(설계서 3.6). 접수 처리는 관리자만 한다.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.access import require_process, scope_by_process
from app.db.models import SupervisorCall
from app.schemas.calls import CallCreate, CallOut

router = APIRouter(prefix="/api/calls", tags=["calls"])


@router.post("", response_model=CallOut, status_code=status.HTTP_201_CREATED)
def create_call(
    payload: CallCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> SupervisorCall:
    require_process(who.principal, payload.process_id)

    call = SupervisorCall(
        requested_by=who.user.user_id,
        inspection_id=payload.inspection_id,
        process_id=payload.process_id,
    )
    db.add(call)
    db.commit()
    db.refresh(call)
    return call


@router.get("", response_model=list[CallOut])
def list_calls(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> list[SupervisorCall]:
    stmt = select(SupervisorCall).order_by(SupervisorCall.requested_at.desc())
    stmt = scope_by_process(stmt, SupervisorCall.process_id, who.principal)
    return list(db.scalars(stmt))


@router.patch("/{call_id}/seen", response_model=CallOut)
def mark_seen(
    call_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> SupervisorCall:
    if not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "관리자만 호출을 접수 처리할 수 있습니다")

    call = db.get(SupervisorCall, call_id)
    if call is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "호출을 찾을 수 없습니다")

    if call.seen_at is None:
        call.seen_at = dt.datetime.now(dt.timezone.utc)
        db.commit()
        db.refresh(call)
    return call


@router.patch("/{call_id}/complete", response_model=CallOut)
def mark_completed(
    call_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> SupervisorCall:
    """처리 완료 (설계서 3.6 v1.7). 확인(seen) 전에는 완료할 수 없다 — 화면의 요청→확인→완료 순서."""
    if not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "관리자만 호출을 완료 처리할 수 있습니다")

    call = db.get(SupervisorCall, call_id)
    if call is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "호출을 찾을 수 없습니다")
    if call.seen_at is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "호출을 먼저 확인(접수)해야 완료할 수 있습니다"
        )

    if call.completed_at is None:
        call.completed_by = who.user.user_id
        call.completed_at = dt.datetime.now(dt.timezone.utc)
        db.commit()
        db.refresh(call)
    return call
