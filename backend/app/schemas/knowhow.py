"""노하우 입력·저장(FR-09) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel


class KnowhowCreate(BaseModel):
    title: str | None = None
    content: str
    conditions: dict | None = None
    defect_codes: list[str] | None = None


class KnowhowOut(BaseModel):
    knowhow_id: int
    author_id: int
    title: str | None
    content: str
    conditions: dict | None
    defect_codes: list[str] | None
    created_at: dt.datetime

    model_config = {"from_attributes": True}
