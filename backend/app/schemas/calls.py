"""관리자 호출(FR-27) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel


class CallCreate(BaseModel):
    process_id: int
    inspection_id: int | None = None


class CallOut(BaseModel):
    call_id: int
    requested_by: int
    inspection_id: int | None
    process_id: int
    requested_at: dt.datetime
    seen_at: dt.datetime | None
    completed_by: int | None = None
    completed_at: dt.datetime | None = None

    model_config = {"from_attributes": True}
