"""라우터가 주입받는 것 — DB 세션과 로그인한 사람."""

from __future__ import annotations

from typing import Annotated, Iterator

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import config
from app.config import COOKIE_NAME
from app.db.models import AppUser, UserSession
from app.db.session import SessionLocal
from app.services import auth as auth_service


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class CurrentUser:
    """살아 있는 세션과 그 사용자. 접근 제어 주체(Principal)는 여기서 만든다."""

    def __init__(self, db: Session, session: UserSession, user: AppUser) -> None:
        self.session = session
        self.user = user
        self.principal = auth_service.principal_of(db, session, user)


DbDep = Annotated[Session, Depends(get_db)]
SessionCookie = Annotated[str | None, Cookie(alias=COOKIE_NAME)]


def current_user(db: DbDep, session_id: SessionCookie = None) -> CurrentUser:
    """쿠키의 세션이 살아 있지 않으면 401. 만료·폐기·위조를 구분해 알려주지 않는다."""
    session = auth_service.get_active_session(db, session_id) if session_id else None
    if session is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "로그인이 필요합니다")
    user = db.get(AppUser, session.user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "로그인이 필요합니다")
    return CurrentUser(db, session, user)


def require_demo_manager(who: Annotated[CurrentUser, Depends(current_user)]) -> CurrentUser:
    """시연 환경의 관리자만 판정 생성과 스트림을 조작할 수 있다."""
    if not config.DEMO_MODE or not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "시연 환경의 관리자만 사용할 수 있습니다")
    return who
