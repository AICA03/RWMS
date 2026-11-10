"""노하우 입력·저장(FR-09) 요청·응답 모양. 3차 MVP 코드다."""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

from app.services.judgement import DEFECT_NAMES


class KnowhowCreate(BaseModel):
    title: str | None = None
    content: str
    author_id: Annotated[int, Field(strict=True, gt=0)] | None = None
    # 키는 프론트가 정했다 (API_REQUESTS.md 1절): source · material · thickness · current ·
    # voltage · gas · other · situation · judgment · result · caution. 여기서는 검증하지 않는다.
    conditions: dict | None = None
    defect_codes: list[str] | None = None

    @field_validator("defect_codes")
    @classmethod
    def _codes_exist(cls, codes: list[str] | None) -> list[str] | None:
        # 배열이라 DB CHECK 가 없다. 코드표(설계서 4장) 밖의 값은 여기서 막는다
        bad = [c for c in codes or [] if c not in DEFECT_NAMES]
        if bad:
            raise ValueError(f"결함 코드는 C01~C11 만 가능합니다: {bad}")
        return codes


class KnowhowUpdate(KnowhowCreate):
    """등록과 같은 입력이며, author_id를 생략하면 기존 작성자를 유지한다."""


class KnowhowPhotoOut(BaseModel):
    """직접 올린 현장 사진 1장 (11-06, 소민 요청 A3). `url` 을 `<img src>` 에 그대로 넣는다 (로그인 필요)."""

    photo_id: int
    url: str


class KnowhowOut(BaseModel):
    knowhow_id: int
    author_id: int
    author_name: str  # 작업자 화면에서 다른 작성자를 이름으로 보이기 위해 (10-21)
    title: str | None
    content: str
    conditions: dict | None
    defect_codes: list[str] | None
    created_at: dt.datetime
    # 10-29 · 현장 지식 번역 (API_REQUESTS.md 12절). source_lang 은 작성자 계정 언어, translations 는
    # 그 언어를 뺀 지원 언어 → {title, content, situation, judgment, caution, other}. 번역 못 한 칸은 없다
    source_lang: str
    translations: dict[str, dict[str, str]]
    # 11-06 · 직접 올린 사진(최대 5장, 올린 순). `conditions.photos`(data URL 문자열) 대신 이것을 쓴다
    photos: list[KnowhowPhotoOut] = []
