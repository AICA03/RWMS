"""품질 보고서·인수인계(FR-08·FR-25) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel


class ReportCreate(BaseModel):
    period_from: dt.date | None = None
    period_to: dt.date | None = None


class ReportOut(BaseModel):
    report_id: int
    report_type: str
    period_from: dt.date | None
    period_to: dt.date | None
    draft_content: str
    final_content: str | None
    citations: list[dict] | None
    confirmed_by: int | None
    confirmed_at: dt.datetime | None
    created_at: dt.datetime

    model_config = {"from_attributes": True}


class ReportConfirm(BaseModel):
    final_content: str
