"""품질 보고서·인수인계(FR-08·FR-25). 생성은 관리자만 — `사용자_시나리오.md`
(Well-Welding, 시나리오10)가 이렇게 가정했지만, `USER_SCENARIOS_v2.md`(US-15)는
"보고서 기능이 허용된 사용자"로 아직 열어둔 질문이다(B-9 대기). 팀 결정이
나오면 `_require_manager` 조건만 바꾸면 된다.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.access import Principal
from app.db.models import Report
from app.schemas.reports import ReportConfirm, ReportCreate, ReportOut
from app.services.report_agent import draft_handover_report, draft_quality_report

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _require_manager(principal: Principal) -> None:
    if not principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "보고서 생성·조회는 관리자만 가능합니다")


@router.post("/quality", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_quality_report(
    payload: ReportCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    _require_manager(who.principal)
    draft, citations = draft_quality_report(
        db, who.principal, payload.period_from, payload.period_to
    )
    report = Report(
        report_type="QUALITY",
        period_from=payload.period_from,
        period_to=payload.period_to,
        draft_content=draft,
        citations=citations,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.post("/handover", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_handover_report(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    _require_manager(who.principal)
    draft, citations = draft_handover_report(db, who.principal)
    report = Report(report_type="HANDOVER", draft_content=draft, citations=citations)
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("", response_model=list[ReportOut])
def list_reports(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> list[Report]:
    _require_manager(who.principal)

    return list(db.scalars(select(Report).order_by(Report.created_at.desc())))


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    _require_manager(who.principal)
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "보고서를 찾을 수 없습니다")
    return report


@router.patch("/{report_id}/confirm", response_model=ReportOut)
def confirm_report(
    report_id: int,
    payload: ReportConfirm,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    _require_manager(who.principal)
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "보고서를 찾을 수 없습니다")

    report.final_content = payload.final_content
    report.confirmed_by = who.user.user_id
    report.confirmed_at = dt.datetime.now(dt.timezone.utc)
    db.commit()
    db.refresh(report)
    return report
