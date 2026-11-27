"""요청마다 보내는 화면 언어 — `X-UI-Language` 헤더 (11-23).

화면 문구는 브라우저에 저장한 언어를, 조치 메모 번역은 계정에 저장한 언어를 따랐다. 계정 하나를 여러 사람이
쓰면(시연 계정) 한 사람이 언어를 바꿀 때 다른 사람 화면의 메모 언어까지 바뀌었다. 화면이 지금 쓰는 언어를
헤더로 보내면 그 요청은 그 언어로 답한다 — 그 계정이 고를 수 있는 언어일 때만, 읽기 전용 접속은 여전히 한국어.
"""

from __future__ import annotations

from conftest import login_as
from fastapi.testclient import TestClient
from test_history_filters import _action, _inspection

from app import config
from app.db.models import AppUser
from app.db.session import SessionLocal
from app.main import create_app


def _memo_language(client, iid: int, header: str | None) -> str:
    headers = {"X-UI-Language": header} if header is not None else {}
    r = client.get(f"/api/inspections/{iid}", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["actions"][0]["content_language"]


def _allow(people, who: str, languages: list[str]) -> None:
    with SessionLocal() as s:
        s.get(AppUser, people["ids"][who]).allowed_languages = languages
        s.commit()


def test_header_language_wins_over_account_language_when_allowed(people):
    _allow(people, "worker", ["ko", "en"])
    iid = _inspection(people)
    w = login_as(people, "worker")
    _action(w, iid, "[판정:결함] 재용접")  # 한국어 계정이 씀 → 영어로 저장

    assert _memo_language(w, iid, None) == "ko", "헤더가 없으면 계정 언어 (지금까지와 같다)"
    assert _memo_language(w, iid, "en") == "en"
    assert _memo_language(w, iid, None) == "ko", "헤더는 그 요청에만 — 계정 언어를 바꾸지 않는다"
    with SessionLocal() as s:
        assert s.get(AppUser, people["ids"]["worker"]).language == "ko"


def test_header_is_ignored_when_not_allowed_or_unknown(people):
    _allow(people, "worker", ["ko", "en"])
    iid = _inspection(people)
    w = login_as(people, "worker")
    _action(w, iid, "[판정:결함] 재용접")

    for bad in ("th", "xx", "", "EN", "en-US"):
        assert _memo_language(w, iid, bad) == "ko", bad
    # 관리자는 4종 전부 고를 수 있다 (11-02 결정)
    assert _memo_language(login_as(people, "manager"), iid, "th") == "th"


def test_read_only_session_stays_korean_whatever_the_header_says(people, monkeypatch):
    iid = _inspection(people)
    _action(login_as(people, "worker"), iid, "[판정:결함] 재용접")
    monkeypatch.setattr(config, "VIEW_LINK_KEY", "k" * 24)
    monkeypatch.setattr(config, "VIEW_LINK_LOGIN_ID", people["logins"]["manager"])
    viewer = TestClient(create_app())
    assert viewer.get(f"/api/auth/view/{'k' * 24}", follow_redirects=False).status_code == 303

    assert _memo_language(viewer, iid, "en") == "ko"
    assert _memo_language(viewer, iid, None) == "ko"
