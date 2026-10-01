"""인증·세션 규칙. HTTP 를 모른다 — 라우터가 쿠키를 붙이고 여기서는 DB 만 본다.

- 비밀번호는 bcrypt 해시와 대조한다 (BR-04 평문 저장 금지).
- 세션은 `user_session` 행이다. 만료 시각을 두고 로그아웃 시 폐기한다 (NFR-12).
- 세션에 그 시점의 담당 공정을 확정해 싣는다 (설계서 3.11). 근무 중에
  담당이 바뀌어도 그 세션에는 반영되지 않는다.
"""

from __future__ import annotations

import datetime as dt
import secrets

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import SESSION_TTL_HOURS
from app.db.access import Principal
from app.db.models import AppUser, Process, UserSession


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def authenticate(db: Session, login_id: str, password: str) -> AppUser | None:
    """사번과 비밀번호가 맞으면 사용자, 아니면 None. 어느 쪽이 틀렸는지 알려주지 않는다."""
    user = db.scalar(select(AppUser).where(AppUser.login_id == login_id))
    if user is None:
        return None
    if not bcrypt.checkpw(password.encode("utf-8"), user.password_hash.encode("ascii")):
        return None
    return user


def create_session(db: Session, user: AppUser) -> UserSession:
    """세션 행을 만든다. 담당 공정은 지금 값으로 고정한다."""
    now = _now()
    row = UserSession(
        session_id=secrets.token_urlsafe(32),
        user_id=user.user_id,
        process_ids=list(user.process_ids or []),
        issued_at=now,
        expires_at=now + dt.timedelta(hours=SESSION_TTL_HOURS),
    )
    db.add(row)
    db.commit()
    return row


def get_active_session(db: Session, session_id: str) -> UserSession | None:
    """살아 있는 세션만 돌려준다. 만료됐거나 폐기됐으면 None."""
    row = db.get(UserSession, session_id)
    if row is None or row.revoked_at is not None or row.expires_at <= _now():
        return None
    return row


def revoke_session(db: Session, session_id: str) -> None:
    """로그아웃. 이미 폐기됐거나 없는 세션이면 아무것도 하지 않는다."""
    row = db.get(UserSession, session_id)
    if row is not None and row.revoked_at is None:
        row.revoked_at = _now()
        db.commit()


def principal_of(db: Session, session: UserSession, user: AppUser) -> Principal:
    """세션에 실린 담당 공정으로 접근 제어 주체를 만든다. 라인은 공정에서 유도한다."""
    pids = tuple(session.process_ids or [])
    lines: tuple[str, ...] = ()
    if pids:
        rows = db.scalars(select(Process.line_code).where(Process.process_id.in_(pids))).all()
        lines = tuple(sorted(set(rows)))
    return Principal(user_id=user.user_id, role=user.role, process_ids=pids, line_codes=lines)
