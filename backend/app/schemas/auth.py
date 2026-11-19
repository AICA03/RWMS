"""인증 API 의 요청·응답 모양. 화면(S-09 로그인)이 보는 계약이다."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    login_id: str = Field(min_length=1, max_length=50, description="회사가 발급한 사번")
    password: str = Field(min_length=1)


class UserOut(BaseModel):
    """로그인한 사람. 비밀번호 해시는 절대 내보내지 않는다."""

    user_id: int
    login_id: str
    name: str
    org: str | None = None
    role: str
    # 서버의 시연 환경 설정과 현재 계정 역할로 계산한다. 별도 사용자 설정이 아니다.
    demo_enabled: bool
    # 읽기 전용 접속 링크로 들어온 세션 (11-17). 바꾸는 요청은 서버가 403 으로 막는다 — 화면은 이 값으로 버튼을 숨길 수 있다
    read_only: bool = False
    # 세션에 실린 담당 공정. app_user 의 현재 값이 아니라 로그인 시점 값이다 (설계서 3.11)
    process_ids: list[int]
    # 계정 언어 (10-26). 화면 언어 기본값·음성 메모 언어·메모 표시 언어
    language: str
    # 관리자가 정한 허용 언어 (10-28). 작업자 설정 팝업은 이 목록만 보여 준다
    allowed_languages: list[str]
