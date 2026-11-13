"""보고서(FR-08·FR-17)·인수인계(FR-25) 요청·응답 모양.

10-21: 최종 HTML 의 보고서 5종에 맞춰 종류별 요청 본문을 나눴다 (frontend/API_REQUESTS.md 2절).
"""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class ReportCreate(BaseModel):
    """품질 현황 (정기). 기간 + 공정(RH·LH) 범위 + 대표 불량 사례(선택, 최대 5건)."""

    period_from: dt.date | None = None
    period_to: dt.date | None = None
    process_id: int | None = None
    inspection_ids: list[int] | None = Field(default=None, max_length=5)


class PerformanceParams(BaseModel):
    # 비어 있으면 목표 대비 평가는 "[확인 필요]" (HTML 과 같다)
    target_rate: float | None = Field(default=None, ge=0, le=100)


class PerformanceCreate(BaseModel):
    """품질 목표 대비 실적 (정기)."""

    period_from: dt.date | None = None
    period_to: dt.date | None = None
    process_id: int | None = None
    params: PerformanceParams = PerformanceParams()
    inspection_ids: list[int] | None = Field(default=None, max_length=5)


class ChangeParams(BaseModel):
    change_at: dt.datetime
    change_note: str = ""


class ChangeCreate(BaseModel):
    """변동점 관리 (정기) — 변경 시점 앞뒤 10건씩 비교."""

    process_id: int | None = None
    params: ChangeParams


class IssueCreate(BaseModel):
    """불량·부적합 보고서 / 부적합 통보서 (발생 건) — 대상 판정 1건 이상."""

    inspection_ids: list[int] = Field(min_length=1, max_length=50)


class HandoverCreate(BaseModel):
    """교대 인수인계 (11-03). 본문 없이 보내면 어제~오늘·전체 범위 — 10-21 계약과 호환."""

    period_from: dt.date | None = None
    period_to: dt.date | None = None
    process_id: int | None = None


class ReportSection(BaseModel):
    title: str
    text: str
    evidence: list[int] = []  # 근거 판정 id


class ReportOut(BaseModel):
    report_id: int
    report_type: str
    period_from: dt.date | None
    period_to: dt.date | None
    process_id: int | None
    params: dict | None
    draft_content: str
    sections: list[ReportSection] | None
    final_content: str | None
    citations: list[dict] | None
    confirmed_by: int | None
    confirmed_at: dt.datetime | None
    created_at: dt.datetime

    model_config = {"from_attributes": True}


class ReportDraftUpdate(BaseModel):
    """확정 전 초안 저장 (10-21). 구역을 같이 주면 구역도 바꾼다."""

    draft_content: str
    sections: list[ReportSection] | None = None


class ReportConfirm(BaseModel):
    final_content: str
