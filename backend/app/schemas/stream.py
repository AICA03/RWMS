"""스트림 시뮬레이션(FR-05) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class StreamStart(BaseModel):
    # 현장 빈도는 30초~2분에 1건 (노션 9/17). 시연은 더 빠르게 돌린다
    interval_sec: float = Field(default=5.0, gt=0, le=600)
    # None 이면 정지할 때까지 돈다
    limit: int | None = Field(default=None, ge=1, le=10000)
    # 이 공정들로만 보낸다. 비우면 전 공정. 시연에서 작업자 화면은 자기 담당 공정만 넣는다
    process_ids: list[int] | None = None


class StreamStatusOut(BaseModel):
    running: bool
    interval_sec: float
    limit: int | None
    judged: int
    last_inspection_id: int | None
    started_at: dt.datetime | None
    stopped_at: dt.datetime | None
    error: str | None
