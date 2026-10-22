"""통계 (S-01 · FR-10). 관리자는 전 라인, 작업자는 담당 공정이 속한 라인.

**여기만 라인 범위를 쓴다** (설계서 3.9 · 5장). 판정 상세는 공정 범위다.
날짜는 `Asia/Seoul` 기준 하루다. `inspected_at` 은 timestamptz 라 그대로 자르면
UTC 날짜가 된다.

필터 `line_code` · `process_id` · `user_id`(그 사람의 담당 공정)와 공정별 집계 `by_process` 는
10-21 에 더했다 (API_REQUESTS.md 4절). 담당 범위 조건은 그대로 먼저 걸린다 — 필터로 범위를
넓힐 수는 없다. 집계 기준은 모델 판정(`status`)이다 — 최종 HTML 의 `cnt()` 도 `r.st` 를 센다.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Date, cast, func, select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.access import scope_statistics
from app.db.models import AppUser, Inspection, InspectionDefect, Process, Task
from app.schemas.stats import DailyCount, DefectCount, ProcessCount, StatsOut
from app.services.judgement import DEFECT_NAMES

router = APIRouter(prefix="/api/stats", tags=["stats"])

TZ = "Asia/Seoul"


def local_date(column):
    """timestamptz 컬럼을 현장 날짜로. 통계와 목록 필터가 같은 식을 쓴다."""
    return cast(func.timezone(TZ, column), Date)


def _today() -> dt.date:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()


@router.get("", response_model=StatsOut)
def get_stats(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    line_code: str | None = None,
    process_id: int | None = None,
    user_id: int | None = None,
) -> StatsOut:
    """기간 통계. 기본은 오늘 하루. `date_to` 는 포함."""
    date_to = date_to or _today()
    date_from = date_from or date_to
    if date_from > date_to:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "date_from 이 date_to 보다 늦습니다"
        )
    if line_code is not None and line_code not in ("A", "B"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "line_code 는 A 또는 B 입니다")
    user_process_ids: list[int] | None = None
    if user_id is not None:
        user = db.get(AppUser, user_id)
        if user is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "근무자를 찾을 수 없습니다")
        user_process_ids = list(user.process_ids or [])

    day = local_date(Inspection.inspected_at)

    def scoped(stmt):
        stmt = stmt.join(Process, Process.process_id == Inspection.process_id)
        stmt = stmt.where(day >= date_from, day <= date_to)
        if line_code is not None:
            stmt = stmt.where(Process.line_code == line_code)
        if process_id is not None:
            stmt = stmt.where(Inspection.process_id == process_id)
        if user_process_ids is not None:
            stmt = stmt.where(Inspection.process_id.in_(user_process_ids))
        return scope_statistics(stmt, who.principal)

    # 상태별 건수
    by_status = dict(
        db.execute(
            scoped(select(Inspection.status, func.count()).select_from(Inspection)).group_by(
                Inspection.status
            )
        ).all()
    )

    # 일별 추세
    daily_rows = db.execute(
        scoped(select(day, Inspection.status, func.count()).select_from(Inspection))
        .group_by(day, Inspection.status)
        .order_by(day)
    ).all()
    daily: dict[dt.date, DailyCount] = {}
    for d, st, n in daily_rows:
        row = daily.setdefault(d, DailyCount(date=d, normal=0, defect=0, hold=0))
        if st == "NORMAL":
            row.normal += n
        elif st == "DEFECT":
            row.defect += n
        elif st == "HOLD":
            row.hold += n

    # 결함별 빈도 — 임계값을 넘은 것만
    defect_rows = db.execute(
        scoped(
            select(InspectionDefect.defect_code, func.count())
            .select_from(Inspection)
            .join(InspectionDefect, InspectionDefect.inspection_id == Inspection.inspection_id)
            .where(InspectionDefect.is_over_threshold.is_(True))
        ).group_by(InspectionDefect.defect_code)
    ).all()
    defects = sorted(
        (DefectCount(defect_code=c, name=DEFECT_NAMES.get(c, c), count=n) for c, n in defect_rows),
        key=lambda x: (-x.count, x.defect_code),
    )

    # 공정별 상태 집계
    proc_rows = db.execute(
        scoped(
            select(Inspection.process_id, Inspection.status, func.count()).select_from(Inspection)
        )
        .group_by(Inspection.process_id, Inspection.status)
        .order_by(Inspection.process_id)
    ).all()
    by_process: dict[int, ProcessCount] = {}
    for pid, st, n in proc_rows:
        row = by_process.setdefault(pid, ProcessCount(process_id=pid, normal=0, defect=0, hold=0))
        if st == "NORMAL":
            row.normal += n
        elif st == "DEFECT":
            row.defect += n
        elif st == "HOLD":
            row.hold += n

    # 확인 필요 작업
    pending = db.scalar(
        scoped(
            select(func.count())
            .select_from(Inspection)
            .join(Task, Task.inspection_id == Inspection.inspection_id)
            .where(Task.status == "NEW")
        )
    )

    return StatsOut(
        date_from=date_from,
        date_to=date_to,
        total=sum(by_status.values()),
        normal=by_status.get("NORMAL", 0),
        defect=by_status.get("DEFECT", 0),
        hold=by_status.get("HOLD", 0),
        pending_tasks=pending or 0,
        defects=defects,
        daily=list(daily.values()),
        by_process=list(by_process.values()),
    )
