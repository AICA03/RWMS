"""공정 단위 TASK(FR-24) 응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel


class TaskOut(BaseModel):
    task_id: int
    inspection_id: int
    process_id: int  # Task 테이블엔 없는 컬럼 — Inspection 조인 결과를 붙여서 채움
    status: str
    acknowledged_by: int | None
    acknowledged_at: dt.datetime | None
    ack_source: str | None
    completed_by: int | None
    completed_at: dt.datetime | None
    created_at: dt.datetime
