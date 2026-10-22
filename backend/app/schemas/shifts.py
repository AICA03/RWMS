"""근무 예정(근무자 관리 캘린더, 10-21) 요청·응답 모양. 시각은 "HH:MM" 문자열로 주고받는다
(프론트 계약 · API_REQUESTS.md 3절)."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field

HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"


class ShiftCreate(BaseModel):
    user_id: int
    date: dt.date
    start: str = Field(pattern=HHMM, examples=["09:00"])
    end: str = Field(pattern=HHMM, examples=["18:00"])
    overnight: bool = False
    task: str = Field(min_length=1, max_length=60)


class ShiftOut(BaseModel):
    shift_id: int
    user_id: int
    date: dt.date
    start: str
    end: str
    overnight: bool
    task: str
    created_at: dt.datetime
