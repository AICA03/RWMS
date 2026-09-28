"""근무자 관리(S-11 · FR-26) 요청·응답 모양. 비밀번호 해시는 절대 내보내지 않는다."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class ProcessOut(BaseModel):
    process_id: int
    line_code: str
    process_no: int
    name: str | None

    model_config = {"from_attributes": True}


class UserOut(BaseModel):
    user_id: int
    login_id: str
    name: str
    org: str | None
    role: str
    # app_user 의 현재 담당. 로그인한 세션에 실린 값과 다를 수 있다 (재로그인해야 반영)
    process_ids: list[int]
    created_at: dt.datetime


class UserUpdate(BaseModel):
    """관리자가 고칠 수 있는 것 — 담당 공정 (설계서 3.10 "관리자가 편집 가능")."""

    process_ids: list[int] = Field(max_length=6)
