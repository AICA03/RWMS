"""전체 공지(10-28 · API_REQUESTS.md 8절) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class NoticeCreate(BaseModel):
    content: str = Field(min_length=1, max_length=500)
    # 게시 종료 예정. None 이면 무기한
    ends_at: dt.datetime | None = None


class NoticeOut(BaseModel):
    notice_id: int
    content: str
    created_by: int
    created_by_name: str
    created_at: dt.datetime
    ends_at: dt.datetime | None
    closed_at: dt.datetime | None
    # 언어 코드 → 번역문 (원문 언어 제외). 저장 때 외부 번역 API 로 만들고, 실패한 언어는 ""
    translations: dict[str, str]
