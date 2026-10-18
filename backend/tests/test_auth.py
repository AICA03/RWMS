"""인증·세션 API — FR-20 사번 로그인 · NFR-12 세션 만료와 로그아웃 시 폐기.

한 테스트가 한 규칙을 확인한다. 실패 메시지가 곧 어긋난 규칙이다.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import select, update

from app.config import COOKIE_NAME
from app.db.models import AppUser, UserSession
from app.db.session import SessionLocal


def _login(client, worker, password=None):
    return client.post(
        "/api/auth/login",
        json={"login_id": worker["login_id"], "password": password or worker["password"]},
    )


def test_login_returns_user_and_httponly_cookie(client, worker):
    r = _login(client, worker)
    assert r.status_code == 200
    body = r.json()
    assert body["login_id"] == worker["login_id"]
    assert body["role"] == "WORKER"
    assert body["process_ids"] == worker["process_ids"]
    assert "password_hash" not in body
    cookie = r.headers["set-cookie"]
    assert COOKIE_NAME in cookie
    assert "httponly" in cookie.lower()


def test_login_wrong_password_is_401_without_cookie(client, worker):
    r = _login(client, worker, password="wrong-" + worker["password"])
    assert r.status_code == 401
    assert "set-cookie" not in r.headers


def test_login_unknown_user_is_401_with_same_message(client, worker):
    bad = client.post("/api/auth/login", json={"login_id": "no_such_user", "password": "x"})
    wrong = _login(client, worker, password="wrong")
    assert bad.status_code == wrong.status_code == 401
    # 사번이 있는지 없는지를 응답으로 구분할 수 없어야 한다
    assert bad.json() == wrong.json()


def test_me_without_session_is_401(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_after_login_returns_same_user(client, worker):
    _login(client, worker)
    r = client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["user_id"] == worker["user_id"]


def test_logout_revokes_session_in_db(client, worker):
    _login(client, worker)
    r = client.post("/api/auth/logout")
    assert r.status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    with SessionLocal() as s:
        row = s.scalar(select(UserSession).where(UserSession.user_id == worker["user_id"]))
        assert row is not None and row.revoked_at is not None


def test_logout_without_session_is_still_204(client):
    assert client.post("/api/auth/logout").status_code == 204


def test_expired_session_is_rejected(client, worker):
    _login(client, worker)
    with SessionLocal() as s:
        s.execute(
            update(UserSession)
            .where(UserSession.user_id == worker["user_id"])
            .values(expires_at=dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=1))
        )
        s.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_session_keeps_process_ids_from_login_time(client, worker):
    """설계서 3.11 — 근무 중 담당이 바뀌어도 그 세션에는 반영되지 않는다."""
    _login(client, worker)
    with SessionLocal() as s:
        s.execute(
            update(AppUser)
            .where(AppUser.user_id == worker["user_id"])
            .values(process_ids=worker["process_ids"][:1])
        )
        s.commit()
    assert client.get("/api/auth/me").json()["process_ids"] == worker["process_ids"]
