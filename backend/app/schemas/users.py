"""근무자 관리(S-11 · FR-26) 요청·응답 모양. 비밀번호 해시는 절대 내보내지 않는다."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field

from app.services.languages import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES

# 계정 언어로 받는 값 (10-26). ko·en·id·th·km·si
LANGUAGE_PATTERN = "^(" + "|".join(SUPPORTED_LANGUAGES) + ")$"


class ProcessOut(BaseModel):
    """공정 = RH · LH 2행 (11-10, 소민 14절 R1). process_id 1 = RH · 2 = LH."""

    process_id: int
    code: str  # "RH" | "LH"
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
    language: str  # 음성 메모·메모 표시 언어 (10-26)
    allowed_languages: list[str]  # 관리자가 정한 허용 언어 (10-28). language 는 이 안에 있다
    created_at: dt.datetime


class UserNameOut(BaseModel):
    """이름 목록 (10-21). 작업자도 읽는다 — 조치·호출·현장 지식의 사람 ID 를 이름으로 보이기 위해.
    담당 공정은 싣지 않는다. 역할은 현장 지식 작성자를 본인+관리자로 거르려고 싣는다 (11-04)."""

    user_id: int
    login_id: str
    name: str
    role: str


class UserUpdate(BaseModel):
    """관리자가 고칠 수 있는 것 — 담당 공정 (설계서 3.10 "관리자가 편집 가능") · 언어.

    안 준 항목은 그대로 둔다 — 작업자 언어 설정 화면은 언어만 보낸다 (API_REQUESTS.md 10절).
    """

    # 작업자는 RH 또는 LH 하나 — 길이 1 (11-10, R4). 관리자는 빈 배열(전체). 역할별 검사는 API 에서
    process_ids: list[int] | None = Field(default=None, max_length=1)
    # 계정 언어 (10-26). allowed_languages 안에 있어야 한다 (아니면 422)
    language: str | None = Field(default=None, pattern=LANGUAGE_PATTERN)
    # 허용 언어 (10-28). 비울 수 없다
    allowed_languages: list[str] | None = Field(default=None, min_length=1, max_length=6)


class MeUpdate(BaseModel):
    """본인이 고치는 것 — 상단 바 설정 패널의 화면 언어 (API_REQUESTS.md 7절)."""

    language: str = Field(pattern=LANGUAGE_PATTERN)


class PasswordChange(BaseModel):
    """본인 비밀번호 변경 (API_REQUESTS.md 9절). 새 비밀번호 길이는 UserCreate.password 와 같다."""

    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=4, max_length=128)


class UserCreate(BaseModel):
    """작업자 계정 발급 (10-13, 근무자 관리 화면의 계정 추가). 관리자 계정은 만들지 않는다.

    사번은 UI 프로토타입과 같은 8자리 숫자. 비밀번호는 bcrypt 해시로만 저장한다 (BR-04).
    """

    login_id: str = Field(pattern=r"^\d{8}$")
    name: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=4, max_length=128)
    # 담당 공정 정확히 하나 — RH 또는 LH (11-10, R4)
    process_ids: list[int] = Field(min_length=1, max_length=1)
    # 계정 언어 (10-26). 음성 메모를 이 언어로 듣고, 메모를 이 언어로 보여 준다
    language: str = Field(default=DEFAULT_LANGUAGE, pattern=LANGUAGE_PATTERN)
    # 허용 언어 (10-28). 생략하면 [language]
    allowed_languages: list[str] | None = Field(default=None, min_length=1, max_length=6)
