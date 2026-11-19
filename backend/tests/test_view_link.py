"""읽기 전용 접속 링크 (11-17, 발표용 QR) — `GET /api/auth/view/<키>`.

비밀번호 없이 정해 둔 계정의 **읽기 전용 세션**을 만든다. 그 세션은 조회만 되고 바꾸는 요청은 전부 403 이다.
막는 곳은 `api/deps.py` 의 `current_user` 하나다 — 새 쓰기 API 가 생겨도 여기 전수 테스트가 잡는다.
"""

from __future__ import annotations

import re
import secrets

import pytest
from conftest import login_as
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import config
from app.config import COOKIE_NAME
from app.db.models import UserSession
from app.db.session import SessionLocal
from app.main import create_app

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
# 세션이 없어도 되는 요청 — 읽기 전용 세션으로도 로그아웃하고 다시 로그인할 수 있어야 한다
OPEN = {"/api/auth/login", "/api/auth/logout"}


@pytest.fixture()
def link(people, monkeypatch):
    """링크를 켠 서버. 보여 줄 계정은 테스트 관리자."""
    key = secrets.token_urlsafe(16)
    monkeypatch.setattr(config, "VIEW_LINK_KEY", key)
    monkeypatch.setattr(config, "VIEW_LINK_LOGIN_ID", people["logins"]["manager"])
    return key


def _enter(key: str) -> tuple[TestClient, object]:
    c = TestClient(create_app())
    return c, c.get(f"/api/auth/view/{key}", follow_redirects=False)


def test_link_is_404_when_not_configured(people, monkeypatch):
    monkeypatch.setattr(config, "VIEW_LINK_KEY", None)
    monkeypatch.setattr(config, "VIEW_LINK_LOGIN_ID", people["logins"]["manager"])
    _, r = _enter("anything")
    assert r.status_code == 404
    assert "set-cookie" not in r.headers


def test_wrong_key_is_404_without_cookie(link):
    _, r = _enter(link + "x")
    assert r.status_code == 404
    assert "set-cookie" not in r.headers


def test_link_opens_a_read_only_session_and_redirects_home(link, people):
    c, r = _enter(link)
    assert r.status_code == 303
    assert r.headers["location"] == "/"
    assert "httponly" in r.headers["set-cookie"].lower()
    me = c.get("/api/auth/me").json()
    assert me["login_id"] == people["logins"]["manager"]
    assert me["read_only"] is True
    # 시연 조작 버튼도 숨긴다 — people 픽스처가 DEMO_MODE 를 켰어도
    assert me["demo_enabled"] is False
    with SessionLocal() as s:
        row = s.get(UserSession, c.cookies[COOKIE_NAME])
        assert row.read_only is True


def test_read_only_session_can_read(link):
    c, _ = _enter(link)
    assert c.get("/api/users").status_code == 200
    assert c.get("/api/inspections?limit=1").status_code == 200


def test_read_only_session_cannot_call_any_write_api(link):
    c, _ = _enter(link)
    checked = 0
    # 라우트 객체 대신 OpenAPI 문서로 훑는다 — 숨긴 쓰기 API 는 없다 (include_in_schema=False 는 화면 파일 GET 하나)
    for route_path, methods in c.app.openapi()["paths"].items():
        if route_path in OPEN:
            continue
        path = re.sub(r"\{[^}]+\}", "1", route_path)
        for method in {m.upper() for m in methods} & UNSAFE:
            r = c.request(method, path)
            assert r.status_code == 403, f"{method} {route_path} → {r.status_code}"
            checked += 1
    assert checked >= 30  # 쓰기 API 를 실제로 훑었는지 (11-17 기준 34개)


def test_read_only_session_can_log_out(link):
    c, _ = _enter(link)
    session_id = c.cookies[COOKIE_NAME]
    assert c.post("/api/auth/logout").status_code == 204
    with SessionLocal() as s:
        assert s.get(UserSession, session_id).revoked_at is not None


def test_password_login_is_not_read_only(link, people):
    c = login_as(people, "manager")
    me = c.get("/api/auth/me").json()
    assert me["read_only"] is False
    assert me["demo_enabled"] is True
    assert c.patch("/api/users/me", json={"language": "ko"}).status_code == 200
    with SessionLocal() as s:
        rows = list(
            s.scalars(select(UserSession).where(UserSession.user_id == people["ids"]["manager"]))
        )
        assert [row.read_only for row in rows] == [False]


def test_read_only_session_ignores_the_account_language(link, people):
    """계정 주인이 언어를 바꿔도 관람 화면은 한국어 (11-19) — 시연 서버에서 관리자 언어가 id 로 바뀌어
    QR 로 들어온 사람 화면이 인도네시아어로 떴다."""
    owner = login_as(people, "manager")
    assert owner.patch("/api/users/me", json={"language": "id"}).status_code == 200
    assert owner.get("/api/auth/me").json()["language"] == "id"
    c, _ = _enter(link)
    assert c.get("/api/auth/me").json()["language"] == "ko"


def test_api_docs_can_be_turned_off(monkeypatch):
    """밖에 여는 서버는 API 문서를 닫는다 (11-19)."""
    assert create_app().openapi_url == "/openapi.json"
    monkeypatch.setattr(config, "API_DOCS", False)
    app = create_app()
    assert (app.openapi_url, app.docs_url, app.redoc_url) == (None, None, None)
