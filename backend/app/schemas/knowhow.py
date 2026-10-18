"""노하우 입력·저장(FR-09) 요청·응답 모양. 3차 MVP 코드다."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, field_validator

from app.services.judgement import DEFECT_NAMES


class KnowhowCreate(BaseModel):
    title: str | None = None
    content: str
    conditions: dict | None = None
    defect_codes: list[str] | None = None

    @field_validator("defect_codes")
    @classmethod
    def _codes_exist(cls, codes: list[str] | None) -> list[str] | None:
        # 배열이라 DB CHECK 가 없다. 코드표(설계서 4장) 밖의 값은 여기서 막는다
        bad = [c for c in codes or [] if c not in DEFECT_NAMES]
        if bad:
            raise ValueError(f"결함 코드는 C01~C09 만 가능합니다: {bad}")
        return codes


class KnowhowOut(BaseModel):
    knowhow_id: int
    author_id: int
    title: str | None
    content: str
    conditions: dict | None
    defect_codes: list[str] | None
    created_at: dt.datetime

    model_config = {"from_attributes": True}
