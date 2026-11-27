"""라우터가 주입받는 것 — DB 세션과 로그인한 사람."""

from __future__ import annotations

from typing import Annotated, Iterator

from fastapi import Cookie, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app import config
from app.config import COOKIE_NAME
from app.db.models import AppUser, UserSession
from app.db.session import SessionLocal
from app.services import auth as auth_service
from app.services.languages import allowed_languages_of


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class CurrentUser:
    """살아 있는 세션과 그 사용자. 접근 제어 주체(Principal)는 여기서 만든다."""

    def __init__(
        self, db: Session, session: UserSession, user: AppUser, ui_language: str | None = None
    ) -> None:
        self.session = session
        self.user = user
        self.ui_language = ui_language
        self.principal = auth_service.principal_of(db, session, user)

    @property
    def language(self) -> str:
        """화면·번역에 쓸 언어. 읽기 전용 접속은 계정에 저장된 언어와 무관하게 한국어다 (11-19) —
        여러 사람이 한 계정으로 들어오므로, 그 계정 주인이 언어를 바꿔도 관람 화면이 따라 바뀌지 않게 한다.

        화면이 `X-UI-Language` 헤더로 지금 쓰는 언어를 보내면 그 요청은 그 언어다 (11-23) — 그 계정이 고를 수
        있는 언어일 때만. 화면 문구는 브라우저 설정을, 메모 번역은 계정 언어를 따라서, 계정을 같이 쓰는 사람이
        언어를 바꾸면 내 화면의 메모 언어만 바뀌던 것을 막는다. 헤더가 없으면 계정 언어 그대로다."""
        if self.session.read_only:
            return "ko"
        allowed = allowed_languages_of(self.user.role, self.user.allowed_languages)
        return self.ui_language if self.ui_language in allowed else self.user.language


DbDep = Annotated[Session, Depends(get_db)]
SessionCookie = Annotated[str | None, Cookie(alias=COOKIE_NAME)]
READ_METHODS = {"GET", "HEAD", "OPTIONS"}
READ_ONLY = "읽기 전용 접속입니다. 내용을 바꿀 수 없습니다"
UI_LANGUAGE_HEADER = "X-UI-Language"


def current_user(request: Request, db: DbDep, session_id: SessionCookie = None) -> CurrentUser:
    """쿠키의 세션이 살아 있지 않으면 401. 만료·폐기·위조를 구분해 알려주지 않는다.

    읽기 전용 세션(접속 링크, 11-17)은 조회만 된다 — 바꾸는 요청은 여기서 403. 로그인한 사람을 쓰는
    API 는 전부 이 함수를 거치므로 한 곳에서 막는다 (tests/test_view_link.py 가 쓰기 API 를 전수 확인)."""
    session = auth_service.get_active_session(db, session_id) if session_id else None
    if session is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "로그인이 필요합니다")
    if session.read_only and request.method not in READ_METHODS:
        raise HTTPException(status.HTTP_403_FORBIDDEN, READ_ONLY)
    user = db.get(AppUser, session.user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "로그인이 필요합니다")
    return CurrentUser(db, session, user, request.headers.get(UI_LANGUAGE_HEADER))


def require_demo_manager(who: Annotated[CurrentUser, Depends(current_user)]) -> CurrentUser:
    """시연 환경의 관리자만 판정 생성과 스트림을 조작할 수 있다."""
    if not config.DEMO_MODE or not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "시연 환경의 관리자만 사용할 수 있습니다")
    return who
