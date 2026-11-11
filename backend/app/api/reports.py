"""보고서(FR-08·FR-17)·인수인계(FR-25). 3차 MVP 코드다.

10-21: 최종 HTML(`reference-v43.html` #viewReports)의 보고서 5종을 그대로 둔다 (API_REQUESTS.md 2절).
  정기  POST /quality · /performance · /change     기간(또는 변경 시점) + 라인·공정 범위
  발생  POST /nonconformance · /notice            대상 판정 1건 이상
  초안  PATCH /{report_id}                        확정 전 초안 저장 (구역별 수정 내용 반영)
        DELETE /{report_id}                       확정 전 초안 삭제 (11-11, 이슈 168). 확정본은 409
구역(sections)은 `services/report_sections.py` 가 HTML 과 같은 문장으로 만들고, 초안 전문은 그 구역을
이은 것이다. LLM 키가 있으면 전문만 다듬는다 — 수치는 집계값 그대로다 (AIR-04).

보고서 5종의 생성·조회는 관리자만 — HTML 도 작업자에게는 보고서 메뉴를 감춘다. `USER_SCENARIOS_v2.md`(US-15)의
"보고서 기능이 허용된 사용자"는 아직 열린 질문이라 팀 결정이 나오면 `_require_manager` 만 바꾼다.
**인수인계(HANDOVER)만 해당 공정 작업자도** 만들고 보고 확정한다 (US-16, 11-10 결정 B) — 작업자는 담당
공정 하나로 고정되고(`_handover_process`), 목록·상세도 담당 공정의 인수인계만 보인다(`_check_access`).
판정 기준은 통계 `basis=final` 과 같은 확정 판정이다 (11-10 결정 C, `services/final_status.py`).
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.access import Principal
from app.db.models import Process, Report
from app.schemas.reports import (
    ChangeCreate,
    HandoverCreate,
    IssueCreate,
    PerformanceCreate,
    ReportConfirm,
    ReportCreate,
    ReportDraftUpdate,
    ReportOut,
)
from app.services import report_sections as rs
from app.services.report_agent import draft_handover, draft_source, write_draft

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _require_manager(principal: Principal) -> None:
    if not principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "보고서 생성·조회는 관리자만 가능합니다")


def _handover_process(principal: Principal, process_id: int | None) -> int | None:
    """인수인계 범위. 관리자는 요청대로(없으면 전체), 작업자는 담당 공정 하나로 고정 (US-16, 11-10 결정 B)."""
    if principal.is_manager:
        return process_id
    if not principal.process_ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "담당 공정이 없습니다")
    if process_id is not None and process_id not in principal.process_ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "담당 공정 밖 인수인계입니다")
    return principal.process_ids[0]


def _check_access(principal: Principal, report: Report) -> None:
    """조회·초안·확정·삭제 권한. 관리자는 전부, 작업자는 담당 공정의 인수인계만 (다른 공정 것은 404 로 감춘다)."""
    if principal.is_manager:
        return
    if report.report_type != "HANDOVER":
        _require_manager(principal)
    if report.process_id not in principal.process_ids:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "보고서를 찾을 수 없거나 담당 공정 밖입니다")


def _place_of(db: DbDep, process_id: int | None) -> str:
    if process_id is None:
        return "전체"
    p = db.get(Process, process_id)
    if p is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "없는 공정입니다")
    return p.code  # "RH" | "LH" (11-10, 소민 14절 R8)


# 기간 상한 — 1년 넘는 기간은 판정 전체 조회·번역·LLM 입력이 커진다 (성우 리뷰 9)
MAX_PERIOD_DAYS = 366


def _check_period(period_from: dt.date | None, period_to: dt.date | None) -> None:
    """from > to 는 0건 보고서가 조용히 저장되므로 422. 둘 다 있을 때만 본다."""
    if period_from is None or period_to is None:
        return
    if period_from > period_to:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "period_from 이 period_to 보다 늦습니다"
        )
    if (period_to - period_from).days > MAX_PERIOD_DAYS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"기간은 {MAX_PERIOD_DAYS}일을 넘을 수 없습니다"
        )


def _rows_by_ids(
    db: DbDep, principal: Principal, inspection_ids: list[int], language: str
) -> list[rs.Row]:
    rows = rs.load_rows(db, rs.ids_stmt(principal, inspection_ids), language)
    missing = set(inspection_ids) - {r.inspection_id for r in rows}
    if missing:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"판정을 찾을 수 없습니다: {sorted(missing)}"
        )
    return rows


def _save(
    db: DbDep,
    *,
    report_type: str,
    sections: list[dict],
    rows: list[rs.Row],
    period_from: dt.date | None = None,
    period_to: dt.date | None = None,
    process_id: int | None = None,
    params: dict | None = None,
    knowhow: list | None = None,
) -> Report:
    text = rs.sections_text(sections)
    # LLM 이 다듬은 글. 근거 검증(report_agent.grounded)에 걸리면 전문 그대로. 출처는 params 에 남긴다
    llm_text = write_draft(report_type, sections, {r.inspection_id for r in rows})
    report = Report(
        report_type=report_type,
        period_from=period_from,
        period_to=period_to,
        process_id=process_id,
        params={**(params or {}), "draft_source": draft_source(llm_text), "basis": "final"},
        draft_content=llm_text or text,
        sections=sections,
        citations=rs.citations_of(
            rows, knowhow if knowhow is not None else rs.relevant_knowhow(db, rows)
        ),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.post("/quality", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_quality_report(
    payload: ReportCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    """품질 현황 (정기). 대표 불량 사례(inspection_ids, 최대 5건)는 params 에 남긴다."""
    _require_manager(who.principal)
    _check_period(payload.period_from, payload.period_to)
    place = _place_of(db, payload.process_id)
    rows = rs.load_rows(
        db,
        rs.period_stmt(who.principal, payload.period_from, payload.period_to, payload.process_id),
        who.user.language,
    )
    reps = (
        _rows_by_ids(db, who.principal, payload.inspection_ids, who.user.language)
        if payload.inspection_ids
        else []
    )
    ks = rs.relevant_knowhow(db, rows)
    sections = rs.build_sections(
        "QUALITY",
        rows,
        db,
        period_from=payload.period_from,
        period_to=payload.period_to,
        place=place,
        language=who.user.language,
        knowhow=ks,
    )
    return _save(
        db,
        report_type="QUALITY",
        sections=sections,
        rows=rows,
        period_from=payload.period_from,
        period_to=payload.period_to,
        process_id=payload.process_id,
        params={"inspection_ids": [r.inspection_id for r in reps]} if reps else None,
        knowhow=ks,
    )


@router.post("/performance", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_performance_report(
    payload: PerformanceCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    """품질 목표 대비 실적 (정기)."""
    _require_manager(who.principal)
    _check_period(payload.period_from, payload.period_to)
    place = _place_of(db, payload.process_id)
    rows = rs.load_rows(
        db,
        rs.period_stmt(who.principal, payload.period_from, payload.period_to, payload.process_id),
        who.user.language,
    )
    reps = (
        _rows_by_ids(db, who.principal, payload.inspection_ids, who.user.language)
        if payload.inspection_ids
        else []
    )
    ks = rs.relevant_knowhow(db, rows)
    sections = rs.build_sections(
        "PERFORMANCE",
        rows,
        db,
        period_from=payload.period_from,
        period_to=payload.period_to,
        place=place,
        target_rate=payload.params.target_rate,
        language=who.user.language,
        knowhow=ks,
    )
    params = {"target_rate": payload.params.target_rate}
    if reps:
        params["inspection_ids"] = [r.inspection_id for r in reps]
    return _save(
        db,
        report_type="PERFORMANCE",
        sections=sections,
        rows=rows,
        period_from=payload.period_from,
        period_to=payload.period_to,
        process_id=payload.process_id,
        params=params,
        knowhow=ks,
    )


@router.post("/change", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_change_report(
    payload: ChangeCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    """변동점 관리 (정기) — 변경 시점 앞뒤 10건씩 비교. 기간은 비교에 든 판정의 양끝 날짜다."""
    _require_manager(who.principal)
    place = _place_of(db, payload.process_id)
    change_at = payload.params.change_at
    if change_at.tzinfo is None:
        change_at = change_at.replace(tzinfo=rs.KST)  # 화면의 datetime-local 은 현장 시각
    before, after = rs.change_rows(
        db, who.principal, change_at, payload.process_id, who.user.language
    )
    rows = before + after
    ks = rs.relevant_knowhow(db, rows)
    sections = rs.build_sections(
        "CHANGE",
        rows,
        db,
        place=place,
        change_at=change_at,
        change_note=payload.params.change_note,
        before=before,
        after=after,
        language=who.user.language,
        knowhow=ks,
    )
    days = [r.inspected_at.astimezone(rs.KST).date() for r in rows]
    return _save(
        db,
        report_type="CHANGE",
        sections=sections,
        rows=rows,
        period_from=min(days) if days else None,
        period_to=max(days) if days else None,
        process_id=payload.process_id,
        params={"change_at": change_at.isoformat(), "change_note": payload.params.change_note},
        knowhow=ks,
    )


def _issue_report(report_type: str, payload: IssueCreate, db: DbDep, who: CurrentUser) -> Report:
    _require_manager(who.principal)
    rows = _rows_by_ids(db, who.principal, payload.inspection_ids, who.user.language)
    ks = rs.relevant_knowhow(db, rows)
    sections = rs.build_sections(
        report_type, rows, db, writer=who.user.name, language=who.user.language, knowhow=ks
    )
    days = [r.inspected_at.astimezone(rs.KST).date() for r in rows]
    return _save(
        db,
        report_type=report_type,
        sections=sections,
        rows=rows,
        period_from=min(days),
        period_to=max(days),
        params={"inspection_ids": [r.inspection_id for r in rows]},
        knowhow=ks,
    )


@router.post("/nonconformance", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_nonconformance_report(
    payload: IssueCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    """불량·부적합 보고서 (발생 건)."""
    return _issue_report("NONCONFORMANCE", payload, db, who)


@router.post("/notice", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_notice_report(
    payload: IssueCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    """부적합 통보서 (발생 건)."""
    return _issue_report("NOTICE", payload, db, who)


@router.post("/handover", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_handover_report(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
    payload: HandoverCreate | None = None,
) -> Report:
    """교대 인수인계 (FR-25 · S-08, 11-03). 구역 8개 + 초안 + 인용. 본문 없이 보내면 어제~오늘,
    관리자는 전체·작업자는 담당 공정 (11-10 결정 B)."""
    payload = payload or HandoverCreate()
    _check_period(payload.period_from, payload.period_to)
    process_id = _handover_process(who.principal, payload.process_id)
    place = _place_of(db, process_id)  # 없는 공정이면 422
    sections, draft, citations, params = draft_handover(
        db,
        who.principal,
        who.user.language,
        period_from=payload.period_from,
        period_to=payload.period_to,
        process_id=process_id,
    )
    params["scope"] = place
    report = Report(
        report_type="HANDOVER",
        period_from=dt.date.fromisoformat(params["period_from"]),
        period_to=dt.date.fromisoformat(params["period_to"]),
        process_id=process_id,
        params=params,
        draft_content=draft,
        sections=sections,
        citations=citations,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("", response_model=list[ReportOut])
def list_reports(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> list[Report]:
    """관리자는 전부, 작업자는 담당 공정의 인수인계만 (11-10 결정 B)."""
    stmt = select(Report).order_by(Report.created_at.desc())
    if not who.principal.is_manager:
        stmt = stmt.where(
            Report.report_type == "HANDOVER",
            Report.process_id.in_(who.principal.process_ids),
        )
    return list(db.scalars(stmt))


def _get(db: DbDep, report_id: int) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "보고서를 찾을 수 없습니다")
    return report


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    report = _get(db, report_id)
    _check_access(who.principal, report)
    return report


@router.patch("/{report_id}", response_model=ReportOut)
def update_draft(
    report_id: int,
    payload: ReportDraftUpdate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    """확정 전 초안 저장 (10-21). 확정된 보고서는 고칠 수 없다 (409)."""
    report = _get(db, report_id)
    _check_access(who.principal, report)
    if report.confirmed_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "확정된 보고서의 초안은 고칠 수 없습니다")
    report.draft_content = payload.draft_content
    if payload.sections is not None:
        report.sections = [s.model_dump() for s in payload.sections]
    db.commit()
    db.refresh(report)
    return report


@router.patch("/{report_id}/confirm", response_model=ReportOut)
def confirm_report(
    report_id: int,
    payload: ReportConfirm,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Report:
    """확정. 이미 확정된 보고서를 다시 확정하면 409 — 확정본·확정자가 덮어써지지 않게 (성우 리뷰 16)."""
    report = _get(db, report_id)
    _check_access(who.principal, report)
    if report.confirmed_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 확정된 보고서입니다")

    report.final_content = payload.final_content
    report.confirmed_by = who.user.user_id
    report.confirmed_at = dt.datetime.now(dt.timezone.utc)
    db.commit()
    db.refresh(report)
    return report


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_draft(
    report_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Response:
    """확정 전 초안 삭제 (11-11, 이슈 168 · BACKEND_SHARE 20절). 확정본은 409 — 초안 수정과 같은 규칙.
    권한은 조회·확정과 같다(`_check_access`): 관리자는 전부, 작업자는 담당 공정의 인수인계 초안만."""
    report = _get(db, report_id)
    _check_access(who.principal, report)
    if report.confirmed_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "확정된 보고서는 삭제할 수 없습니다")
    db.delete(report)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
