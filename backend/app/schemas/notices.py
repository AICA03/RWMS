"""전체 공지(10-28 · API_REQUESTS.md 8절) · 공정 지정 공지(11-27) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class NoticeCreate(BaseModel):
    content: str = Field(min_length=1, max_length=500)
    # 게시 종료 예정. None 이면 무기한
    ends_at: dt.datetime | None = None


class ScopedNoticeCreate(NoticeCreate):
    """`POST /api/notices/scoped` — 대상 공정. None 이면 전체, 배열이면 그 공정(RH·LH) 담당자만 (11-27)."""

    target_process_ids: list[int] | None = None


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
    # 대상 공정 (11-27). None = 전체
    target_process_ids: list[int] | None = None
