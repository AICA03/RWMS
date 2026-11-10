"""통계 (S-01 · FR-10). 관리자는 전 공정, 작업자는 담당 공정(RH 또는 LH).

11-10 공정 RH/LH 전환(소민 14절 R6)으로 「라인」 범위·`line_code` 필터는 없앴다 — 통계 범위 = 공정 범위.
날짜는 `Asia/Seoul` 기준 하루다. `inspected_at` 은 timestamptz 라 그대로 자르면
UTC 날짜가 된다.

필터 `process_id` · `user_id`(그 사람의 담당 공정)와 공정별 집계 `by_process`(code 포함)는
10-21 에 더했다 (API_REQUESTS.md 4절). 담당 범위 조건은 그대로 먼저 걸린다 — 필터로 범위를
넓힐 수는 없다. 집계 기준은 기본 모델 판정(`status`)이다. `by_bead`(11-10)는 공정 × 비드 순번별
모델 판정 집계 — 세트 판정의 `beads` 만 센다.

`basis=final`(10-28, API_REQUESTS.md 4절)은 **확정 판정** 기준 — 마지막 조치의 `[판정:…]`
(정상 → NORMAL · 결함 → DEFECT · 그 밖(추가 검사 필요) → HOLD), 표시가 없으면
`result_status`(NORMAL 이면 NORMAL, 아니면 DEFECT), 조치가 없으면 모델 판정. 화면의
`result-model.ts` (`toRecord` 의 `st`) 와 같은 규칙이라 서버·화면 숫자가 맞는다.
결함별 빈도와 확인 필요 TASK 는 모델 판정 기준 그대로다.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Date, case, cast, func, select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.access import scope_statistics
from app.db.models import ActionRecord, AppUser, Inspection, InspectionDefect, Process, Task
from app.schemas.stats import BeadCount, DailyCount, DefectCount, ProcessCount, StatsOut
from app.services.judgement import DEFECT_NAMES

router = APIRouter(prefix="/api/stats", tags=["stats"])

TZ = "Asia/Seoul"


def local_date(column):
    """timestamptz 컬럼을 현장 날짜로. 통계와 목록 필터가 같은 식을 쓴다."""
    return cast(func.timezone(TZ, column), Date)


def _today() -> dt.date:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()


def _final_status():
    """확정 판정 식과 그에 필요한 '마지막 조치' 서브쿼리. 조치 표시는 번역하지 않으므로 영어로
    저장된 메모에도 `[판정:…]` 이 그대로 있다 (memo_translation.MARKER)."""
    last = (
        select(ActionRecord.inspection_id, ActionRecord.content, ActionRecord.result_status)
        .distinct(ActionRecord.inspection_id)
        .order_by(
            ActionRecord.inspection_id,
            ActionRecord.performed_at.desc(),
            ActionRecord.action_id.desc(),
        )
        .subquery("last_action")
    )
    expr = case(
        (last.c.content.is_(None), Inspection.status),
        (last.c.content.like("[판정:정상]%"), "NORMAL"),
        (last.c.content.like("[판정:결함]%"), "DEFECT"),
        (last.c.content.like("[판정:%"), "HOLD"),
        (last.c.result_status == "NORMAL", "NORMAL"),
        else_="DEFECT",
    )
    return last, expr


@router.get("", response_model=StatsOut)
def get_stats(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    process_id: int | None = None,
    user_id: int | None = None,
    basis: str = "model",
) -> StatsOut:
    """기간 통계. 기본은 오늘 하루. `date_to` 는 포함. `basis` 는 `model`(기본) 또는 `final`."""
    if basis not in ("model", "final"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "basis 는 model 또는 final 입니다"
        )
    date_to = date_to or _today()
    date_from = date_from or date_to
    if date_from > date_to:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "date_from 이 date_to 보다 늦습니다"
        )
    user_process_ids: list[int] | None = None
    if user_id is not None:
        user = db.get(AppUser, user_id)
        if user is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "근무자를 찾을 수 없습니다")
        user_process_ids = list(user.process_ids or [])

    day = local_date(Inspection.inspected_at)
    if basis == "final":
        last_action, status_col = _final_status()
    else:
        last_action, status_col = None, Inspection.status

    def scoped(stmt):
        if last_action is not None:
            stmt = stmt.outerjoin(
                last_action, last_action.c.inspection_id == Inspection.inspection_id
            )
        stmt = stmt.where(day >= date_from, day <= date_to)
        if process_id is not None:
            stmt = stmt.where(Inspection.process_id == process_id)
        if user_process_ids is not None:
            stmt = stmt.where(Inspection.process_id.in_(user_process_ids))
        return scope_statistics(stmt, who.principal)

    # 상태별 건수
    by_status = dict(
        db.execute(
            scoped(select(status_col, func.count()).select_from(Inspection)).group_by(status_col)
        ).all()
    )

    # 일별 추세
    daily_rows = db.execute(
        scoped(select(day, status_col, func.count()).select_from(Inspection))
        .group_by(day, status_col)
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
        scoped(select(Inspection.process_id, status_col, func.count()).select_from(Inspection))
        .group_by(Inspection.process_id, status_col)
        .order_by(Inspection.process_id)
    ).all()
    codes = dict(db.execute(select(Process.process_id, Process.code)).all())
    by_process: dict[int, ProcessCount] = {}
    for pid, st, n in proc_rows:
        row = by_process.setdefault(
            pid, ProcessCount(process_id=pid, code=codes.get(pid, "?"), normal=0, defect=0, hold=0)
        )
        if st == "NORMAL":
            row.normal += n
        elif st == "DEFECT":
            row.defect += n
        elif st == "HOLD":
            row.hold += n

    # 공정 × 비드 순번별 모델 판정 (11-10, R6). 세트 판정의 beads JSON 을 풀어 센다 — 판정 수천 건까지는 충분
    by_bead: dict[tuple[int, int], BeadCount] = {}
    for pid, beads in db.execute(
        scoped(
            select(Inspection.process_id, Inspection.beads)
            .select_from(Inspection)
            .where(Inspection.beads.is_not(None))
        )
    ).all():
        for b in beads or []:
            row = by_bead.setdefault(
                (pid, b["bead_no"]),
                BeadCount(process_id=pid, bead_no=b["bead_no"], normal=0, defect=0, hold=0),
            )
            if b["status"] == "NORMAL":
                row.normal += 1
            elif b["status"] == "DEFECT":
                row.defect += 1
            elif b["status"] == "HOLD":
                row.hold += 1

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
        by_bead=[by_bead[k] for k in sorted(by_bead)],
    )
