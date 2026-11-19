"""인증 API — FR-20 사번 로그인 · NFR-12 세션.

POST /api/auth/login   사번·비밀번호 → 세션 쿠키 + 사용자
POST /api/auth/logout  세션 폐기 + 쿠키 삭제. 세션이 없어도 204
GET  /api/auth/me      쿠키의 세션이 살아 있으면 사용자, 아니면 401
GET  /api/auth/view/<키>  읽기 전용 접속 링크 (11-17) — 비밀번호 없이 읽기 전용 세션 쿠키 + 첫 화면으로
"""

from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from app import config
from app.api.deps import CurrentUser, DbDep, SessionCookie, current_user
from app.config import COOKIE_NAME, COOKIE_SECURE, SESSION_TTL_HOURS
from app.db.models import AppUser, UserSession
from app.schemas.auth import LoginRequest, UserOut
from app.services import auth as auth_service
from app.services.languages import allowed_languages_of

router = APIRouter(prefix="/api/auth", tags=["auth"])

LOGIN_FAILED = "사번 또는 비밀번호가 맞지 않습니다"


def _user_out(user: AppUser, session: UserSession) -> UserOut:
    return UserOut(
        user_id=user.user_id,
        login_id=user.login_id,
        name=user.name,
        org=user.org,
        role=user.role,
        demo_enabled=config.DEMO_MODE and user.role == "MANAGER" and not session.read_only,
        read_only=session.read_only,
        process_ids=list(session.process_ids or []),
        # 읽기 전용 접속은 계정 언어를 따르지 않는다 (deps.CurrentUser.language, 11-19)
        language="ko" if session.read_only else user.language,
        allowed_languages=allowed_languages_of(user.role, user.allowed_languages),
    )


def _set_cookie(response: Response, session: UserSession) -> None:
    response.set_cookie(
        COOKIE_NAME,
        session.session_id,
        max_age=int(SESSION_TTL_HOURS * 3600),
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )


@router.post("/login", response_model=UserOut)
def login(body: LoginRequest, response: Response, db: DbDep) -> UserOut:
    user = auth_service.authenticate(db, body.login_id, body.password)
    if user is None:
        # 사번이 없는지 비밀번호가 틀렸는지 구분해 주지 않는다
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, LOGIN_FAILED)
    session = auth_service.create_session(db, user)
    _set_cookie(response, session)
    return _user_out(user, session)


@router.get("/view/{key}", status_code=status.HTTP_303_SEE_OTHER, response_class=RedirectResponse)
def view_link(key: str, db: DbDep) -> RedirectResponse:
    """읽기 전용 접속 링크 (11-17, 발표용 QR). 키가 맞으면 `VIEW_LINK_LOGIN_ID` 계정의 읽기 전용 세션을
    만들고 첫 화면으로 보낸다 — 보는 것은 그 계정과 같고, 바꾸는 요청은 전부 403 (api/deps.py).
    꺼져 있거나 키가 틀리면 404 — 이런 주소가 있는지도 알려주지 않는다."""
    wanted, login_id = config.VIEW_LINK_KEY, config.VIEW_LINK_LOGIN_ID
    if not wanted or not login_id or not secrets.compare_digest(key.encode(), wanted.encode()):
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    user = db.scalar(select(AppUser).where(AppUser.login_id == login_id))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    response = RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    _set_cookie(response, auth_service.create_session(db, user, read_only=True))
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbDep, session_id: SessionCookie = None) -> None:
    if session_id:
        auth_service.revoke_session(db, session_id)
    response.delete_cookie(COOKIE_NAME, path="/")


@router.get("/me", response_model=UserOut)
def me(who: Annotated[CurrentUser, Depends(current_user)]) -> UserOut:
    return _user_out(who.user, who.session)
