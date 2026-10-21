"""근무 예정 (근무자 관리 캘린더 · 10-21 · API_REQUESTS.md 3절).

GET    /api/shifts?date_from&date_to   기간 안 근무 예정. 관리자는 전체, 작업자는 본인
POST   /api/shifts                      관리자만. 같은 사람의 시간 겹침은 409
DELETE /api/shifts/{shift_id}           관리자만. 204

시간 규칙은 최종 HTML(`#wmShiftForm`)과 같다 — 주간은 퇴근 > 출근, 야간은 퇴근 ≤ 출근(다음 날).
겹침은 [출근, 퇴근) 구간이 한 점이라도 겹치면 막는다. 실제 출퇴근 기록이 아니다.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import AppUser, Shift
from app.schemas.shifts import ShiftCreate, ShiftOut

router = APIRouter(prefix="/api/shifts", tags=["shifts"])


def _hhmm(t: dt.time) -> str:
    return t.strftime("%H:%M")


def _to_out(s: Shift) -> ShiftOut:
    return ShiftOut(
        shift_id=s.shift_id,
        user_id=s.user_id,
        date=s.date,
        start=_hhmm(s.start),
        end=_hhmm(s.end),
        overnight=s.overnight,
        task=s.task,
        created_at=s.created_at,
    )


def _span(
    date: dt.date, start: dt.time, end: dt.time, overnight: bool
) -> tuple[dt.datetime, dt.datetime]:
    """근무 구간 [출근, 퇴근). 야간이면 퇴근은 다음 날이다."""
    a = dt.datetime.combine(date, start)
    b = dt.datetime.combine(date + dt.timedelta(days=1) if overnight else date, end)
    return a, b


def _require_manager(who: CurrentUser) -> None:
    if not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "근무 예정은 관리자만 등록합니다")


@router.get("", response_model=list[ShiftOut])
def list_shifts(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
) -> list[ShiftOut]:
    stmt = select(Shift).order_by(Shift.date, Shift.start, Shift.shift_id)
    if date_from is not None:
        stmt = stmt.where(Shift.date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Shift.date <= date_to)
    if not who.principal.is_manager:
        stmt = stmt.where(Shift.user_id == who.user.user_id)
    return [_to_out(s) for s in db.scalars(stmt)]


@router.post("", response_model=ShiftOut, status_code=status.HTTP_201_CREATED)
def create_shift(
    payload: ShiftCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> ShiftOut:
    _require_manager(who)
    if db.get(AppUser, payload.user_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "근무자를 찾을 수 없습니다")

    start = dt.time.fromisoformat(payload.start)
    end = dt.time.fromisoformat(payload.end)
    if (not payload.overnight and end <= start) or (payload.overnight and end > start):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "근무일·업무와 시간을 확인해 주세요. 야간 근무는 야간을 선택해 주세요.",
        )

    a, b = _span(payload.date, start, end, payload.overnight)
    # 겹침 후보는 전날~다음 날 근무뿐이다 (야간은 다음 날로 넘어가므로 양쪽 하루씩 본다)
    nearby = db.scalars(
        select(Shift).where(
            Shift.user_id == payload.user_id,
            Shift.date >= payload.date - dt.timedelta(days=1),
            Shift.date <= payload.date + dt.timedelta(days=1),
        )
    )
    for s in nearby:
        x, y = _span(s.date, s.start, s.end, s.overnight)
        if a < y and x < b:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "해당 근무자의 기존 일정과 시간이 겹칩니다"
            )

    shift = Shift(
        user_id=payload.user_id,
        date=payload.date,
        start=start,
        end=end,
        overnight=payload.overnight,
        task=payload.task.strip(),
    )
    db.add(shift)
    db.commit()
    db.refresh(shift)
    return _to_out(shift)


@router.delete("/{shift_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shift(
    shift_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Response:
    _require_manager(who)
    shift = db.get(Shift, shift_id)
    if shift is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "근무 예정을 찾을 수 없습니다")
    db.delete(shift)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
