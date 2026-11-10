"""현장 지식 작성자 선택 — 실제 DB·번역 API 없이 실제 요청/저장/조회 경로를 검증한다."""

from __future__ import annotations

import datetime as dt
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.api import deps, knowhow
from app.db.access import Principal
from app.db.models import AppUser, Knowhow
from app.main import create_app


@pytest.fixture()
def author_api(monkeypatch):
    """DB 세션만 메모리 저장 대역으로 바꾸고 인증·라우트·요청 검증은 그대로 쓴다."""
    no_connect = Mock(side_effect=AssertionError("실제 DB 연결 금지"))
    monkeypatch.setattr(Engine, "connect", no_connect)
    users = {
        user_id: SimpleNamespace(user_id=user_id, role=role, name=name, language=language)
        for user_id, role, name, language in (
            (1, "WORKER", "본인 작업자", "ko"),
            (2, "WORKER", "다른 작업자", "th"),
            (10, "MANAGER", "관리자", "en"),
            (11, "MANAGER", "다른 관리자", "id"),
        )
    }
    existing = Knowhow(
        knowhow_id=50,
        author_id=1,
        title="기존 제목",
        content="기존 조치",
        conditions={},
        defect_codes=[],
        created_at=dt.datetime(2026, 11, 10, tzinfo=dt.timezone.utc),
        source_language="ko",
        translations={},
    )
    rows = {50: existing}
    saved = {}
    db = Mock(spec=Session)

    def get(model, row_id):
        return users.get(row_id) if model is AppUser else rows.get(row_id)

    def add(row):
        row.knowhow_id = max(rows) + 1
        row.created_at = existing.created_at
        rows[row.knowhow_id] = row

    def commit():
        saved.update({key: row.author_id for key, row in rows.items()})

    db.get.side_effect = get
    db.add.side_effect = add
    db.commit.side_effect = commit
    db.execute.side_effect = lambda _stmt: SimpleNamespace(
        all=lambda: [(row, users[row.author_id].name) for row in rows.values()]
    )
    db.scalars.return_value = []
    translate = Mock(return_value={})
    embed = Mock()
    monkeypatch.setattr(knowhow, "_translations", translate)
    monkeypatch.setattr(knowhow.similar_cases, "embed_knowhow", embed)
    app = create_app()
    app.dependency_overrides[deps.get_db] = lambda: db

    def login_as(user_id):
        if user_id is None:
            app.dependency_overrides.pop(deps.current_user, None)
        else:
            user = users[user_id]
            who = SimpleNamespace(
                user=user,
                principal=Principal(user_id=user_id, role=user.role, process_ids=(1,)),
            )
            app.dependency_overrides[deps.current_user] = lambda: who

    with TestClient(app) as client:
        yield SimpleNamespace(
            client=client,
            login_as=login_as,
            db=db,
            users=users,
            rows=rows,
            saved=saved,
            translate=translate,
            embed=embed,
        )
    no_connect.assert_not_called()


def assert_saved_author(api, response, author_id):
    """응답뿐 아니라 저장된 작성자와 후속 목록 조회까지 일치하는지 확인한다."""
    result = response.json()
    row_id = result["knowhow_id"]
    author = api.users[author_id]
    assert api.saved[row_id] == author_id
    assert result["author_id"] == author_id
    assert result["author_name"] == author.name
    assert result["source_lang"] == author.language
    api.db.commit.assert_called_once()
    api.translate.assert_called_once_with(api.rows[row_id], author.language)
    api.embed.assert_called_once_with(api.rows[row_id])
    listing = api.client.get("/api/knowhow")
    assert listing.status_code == 200
    reread = next(row for row in listing.json() if row["knowhow_id"] == row_id)
    assert reread["author_id"] == author_id
    assert reread["author_name"] == author.name


@pytest.mark.parametrize("actor", [1, 10])
@pytest.mark.parametrize("target", ["omitted", None, 1, 2, 10, 11, 999])
def test_create_author_selection(author_api, actor, target):
    api = author_api
    api.login_as(actor)
    payload = {"title": "현장 지식", "content": "노즐 확인", "defect_codes": []}
    if target != "omitted":
        payload["author_id"] = target
    chosen = actor if target in ("omitted", None) else target
    expected = 422 if chosen == 999 else (403 if chosen in (1, 2) and chosen != actor else 201)
    response = api.client.post("/api/knowhow", json=payload)
    assert response.status_code == expected, response.text
    if expected == 201:
        api.db.add.assert_called_once()
        assert_saved_author(api, response, chosen)
    else:
        api.db.add.assert_not_called()
        api.db.commit.assert_not_called()
        api.translate.assert_not_called()
        api.embed.assert_not_called()


@pytest.mark.parametrize("actor", [1, 10])
@pytest.mark.parametrize("target", ["omitted", None, 1, 2, 10, 11, 999])
def test_update_author_selection(author_api, actor, target):
    api = author_api
    api.login_as(actor)
    payload = {"title": "수정 제목", "content": "수정 조치", "defect_codes": []}
    if target != "omitted":
        payload["author_id"] = target
    chosen = 1 if target in ("omitted", None) else target
    expected = 422 if chosen == 999 else (403 if chosen == 2 else 200)
    response = api.client.patch("/api/knowhow/50", json=payload)
    assert response.status_code == expected, response.text
    api.db.add.assert_not_called()
    if expected == 200:
        assert_saved_author(api, response, chosen)
        assert api.rows[50].content == "수정 조치"
    else:
        api.db.commit.assert_not_called()
        api.translate.assert_not_called()
        api.embed.assert_not_called()
        assert api.rows[50].author_id == 1
        assert api.rows[50].content == "기존 조치"


@pytest.mark.parametrize("method,path", [("POST", "/api/knowhow"), ("PATCH", "/api/knowhow/50")])
@pytest.mark.parametrize("invalid", [0, -1, True, 1.5, "10", {}, []])
def test_author_id_rejects_invalid_values(author_api, method, path, invalid):
    api = author_api
    api.login_as(1)
    response = api.client.request(method, path, json={"content": "내용", "author_id": invalid})
    assert response.status_code == 422, response.text
    api.db.commit.assert_not_called()
    api.translate.assert_not_called()
    api.embed.assert_not_called()


@pytest.mark.parametrize("actor", [None, 2])
def test_edit_author_choice_does_not_grant_edit_access(author_api, actor):
    api = author_api
    api.login_as(actor)
    response = api.client.patch("/api/knowhow/50", json={"content": "도용", "author_id": 999})
    assert response.status_code == (401 if actor is None else 403), response.text
    api.db.commit.assert_not_called()
    api.translate.assert_not_called()
    api.embed.assert_not_called()
    assert api.rows[50].content == "기존 조치"


def test_create_requires_login(author_api):
    api = author_api
    api.login_as(None)
    response = api.client.post("/api/knowhow", json={"content": "내용", "author_id": 10})
    assert response.status_code == 401
    api.db.add.assert_not_called()
    api.db.commit.assert_not_called()


def test_missing_knowledge_is_checked_before_selected_author(author_api):
    api = author_api
    api.login_as(1)
    response = api.client.patch("/api/knowhow/999", json={"content": "내용", "author_id": 999})
    assert response.status_code == 404
    api.db.commit.assert_not_called()


@pytest.mark.parametrize(
    "method,path", [("PATCH", "/api/knowhow/50"), ("DELETE", "/api/knowhow/50")]
)
def test_worker_cannot_edit_or_delete_after_transferring_author(author_api, method, path):
    api = author_api
    api.login_as(1)
    transfer = api.client.patch("/api/knowhow/50", json={"content": "내용", "author_id": 10})
    assert transfer.status_code == 200
    assert api.saved[50] == 10
    api.db.commit.reset_mock()
    response = api.client.request(method, path, json={"content": "내용", "author_id": 1})
    assert response.status_code == 403
    api.db.commit.assert_not_called()
    api.db.delete.assert_not_called()


def test_worker_cannot_upload_photos_after_transferring_author(author_api):
    api = author_api
    api.login_as(1)
    transfer = api.client.patch("/api/knowhow/50", json={"content": "내용", "author_id": 10})
    assert transfer.status_code == 200
    assert api.saved[50] == 10
    api.db.commit.reset_mock()
    response = api.client.post(
        "/api/knowhow/50/photos", files={"file": ("test.jpg", b"\xff\xd8\xfftest", "image/jpeg")}
    )
    assert response.status_code == 403
    api.db.add.assert_not_called()
    api.db.commit.assert_not_called()
