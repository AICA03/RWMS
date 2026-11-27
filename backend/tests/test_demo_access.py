"""시연 권한 회귀 검사 — 실제 DB·모델·스트림 대신 테스트 대역만 호출한다."""

from __future__ import annotations

import datetime as dt
import runpy
from types import SimpleNamespace
from unittest.mock import Mock, PropertyMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app import config
from app.api import auth, deps, inspections, stream
from app.db.access import Principal
from app.main import create_app
from app.services import defect_thresholds, memo_translation, part_side
from app.services.stream import StreamRunner, StreamStatus


@pytest.mark.parametrize(
    ("value", "enabled"), [(None, False), ("", False), ("0", False), ("1", True)]
)
def test_demo_mode_defaults_off_and_requires_explicit_opt_in(monkeypatch, value, enabled):
    if value is None:
        monkeypatch.delenv("DEMO_MODE", raising=False)
    else:
        monkeypatch.setenv("DEMO_MODE", value)
    assert runpy.run_path(config.__file__)["DEMO_MODE"] is enabled


@pytest.fixture()
def isolated_api(monkeypatch):
    """인증만 대체하고 실제 라우트·권한 의존성·응답 변환을 검증한다."""
    no_connect = Mock(side_effect=AssertionError("이 테스트는 실제 DB에 연결하면 안 된다"))
    monkeypatch.setattr(Engine, "connect", no_connect)
    db = Mock(spec=Session)
    sample = SimpleNamespace(sample_id="synthetic-sample", image_paths=[])
    db.get.return_value = sample
    judged = SimpleNamespace(
        inspection=SimpleNamespace(
            inspection_id=11,
            sample_id=sample.sample_id,
            process_id=1,
            status="NORMAL",
            threshold=0.8,
            is_conflict=False,
            inspected_at=dt.datetime(2026, 11, 10, tzinfo=dt.timezone.utc),
            image_no=None,
            image_score=0.1,
            image_missing=False,
            audio_score=None,
            audio_missing=True,
            sensor_score=None,
            sensor_missing=True,
            severity_grade=None,
            severity_note=None,
            beads=[],
        ),
        defects=[],
        note="test stub",
    )
    judge = Mock(return_value=judged)
    monkeypatch.setattr(inspections, "judge_sample", judge)
    # 응답의 `side` 는 공정 표(RH·LH, 11-10)에서 온다 — DB 대신 고정 대역
    monkeypatch.setattr(part_side, "process_codes", lambda _db: {1: "RH", 2: "LH"})
    # 공정별 임계값 조회(11-27)는 DB 를 읽는다 — 격리 테스트라 빈 값으로 둔다
    monkeypatch.setattr(defect_thresholds, "thresholds_for", lambda _db, _ids: {})
    runner = Mock(spec=StreamRunner)
    runner.start.return_value = StreamStatus(running=True)
    runner.stop.return_value = StreamStatus(running=False)
    status_read = PropertyMock(return_value=StreamStatus(running=False))
    type(runner).status = status_read
    monkeypatch.setattr(stream, "runner", runner)
    app = create_app()
    app.dependency_overrides[deps.get_db] = lambda: db

    def login_as(role: str | None):
        if role is None:
            app.dependency_overrides.pop(deps.current_user, None)
            return None
        who = SimpleNamespace(
            principal=Principal(user_id=1, role=role, process_ids=(1,)),
            user=SimpleNamespace(
                user_id=1,
                login_id="test-user",
                name="테스트",
                org=None,
                role=role,
                language="ko",
                allowed_languages=["ko"],
            ),
            session=SimpleNamespace(session_id="test-session", process_ids=[1], read_only=False),
            language="ko",
        )
        app.dependency_overrides[deps.current_user] = lambda: who
        return who

    with TestClient(app) as client:
        yield SimpleNamespace(
            client=client,
            login_as=login_as,
            db=db,
            sample=sample,
            judge=judge,
            runner=runner,
            status_read=status_read,
        )
    no_connect.assert_not_called()


@pytest.mark.parametrize("demo_mode", [False, True])
@pytest.mark.parametrize("role", [None, "WORKER", "MANAGER"])
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("POST", "/api/inspections", {"sample_id": "synthetic-sample", "process_id": 1}),
        ("POST", "/api/stream/start", {"interval_sec": 30, "limit": 2, "process_ids": [1]}),
        ("POST", "/api/stream/stop", None),
        ("GET", "/api/stream/status", None),
    ],
)
def test_demo_endpoints_require_demo_mode_and_manager(
    isolated_api, monkeypatch, demo_mode, role, method, path, payload
):
    monkeypatch.setattr(config, "DEMO_MODE", demo_mode, raising=False)
    isolated_api.login_as(role)
    response = isolated_api.client.request(method, path, json=payload)
    allowed = demo_mode and role == "MANAGER"
    expected = (
        (201 if path == "/api/inspections" else 200) if allowed else (401 if role is None else 403)
    )
    assert response.status_code == expected, response.text
    for name in ("add", "add_all", "flush", "commit", "execute"):
        getattr(isolated_api.db, name).assert_not_called()
    if not allowed:
        isolated_api.db.get.assert_not_called()
        isolated_api.judge.assert_not_called()
        isolated_api.runner.start.assert_not_called()
        isolated_api.runner.stop.assert_not_called()
        isolated_api.status_read.assert_not_called()
    elif path == "/api/inspections":
        isolated_api.judge.assert_called_once_with(isolated_api.db, isolated_api.sample, 1)
        assert response.json()["stub_note"] == "test stub"
    elif path.endswith("/start"):
        isolated_api.runner.start.assert_called_once_with(30, 2, [1])
        assert response.json()["running"] is True
    elif path.endswith("/stop"):
        isolated_api.runner.stop.assert_called_once_with()
        assert response.json()["running"] is False
    else:
        isolated_api.status_read.assert_called_once_with()


@pytest.mark.parametrize("demo_mode", [False, True])
@pytest.mark.parametrize("role", ["WORKER", "MANAGER"])
def test_login_and_me_report_server_demo_capability(isolated_api, monkeypatch, demo_mode, role):
    monkeypatch.setattr(config, "DEMO_MODE", demo_mode, raising=False)
    who = isolated_api.login_as(role)
    monkeypatch.setattr(auth.auth_service, "authenticate", Mock(return_value=who.user))
    monkeypatch.setattr(auth.auth_service, "create_session", Mock(return_value=who.session))
    login = isolated_api.client.post(
        "/api/auth/login", json={"login_id": "test-user", "password": "test-password"}
    )
    me = isolated_api.client.get("/api/auth/me")
    for response in (login, me):
        assert response.status_code == 200
        assert response.json()["demo_enabled"] is (demo_mode and role == "MANAGER")
    isolated_api.db.commit.assert_not_called()


@pytest.mark.parametrize("demo_mode", [False, True])
def test_worker_inspection_read_is_not_gated_by_demo_mode(isolated_api, monkeypatch, demo_mode):
    monkeypatch.setattr(config, "DEMO_MODE", demo_mode, raising=False)
    isolated_api.login_as("WORKER")
    isolated_api.db.scalar.return_value = 0
    isolated_api.db.scalars.return_value = []
    response = isolated_api.client.get("/api/inspections")
    assert response.status_code == 200
    assert response.json() == []
    isolated_api.judge.assert_not_called()


@pytest.mark.parametrize("demo_mode", [False, True])
@pytest.mark.parametrize("process_id", [1, 2])
def test_worker_action_keeps_own_process_access(isolated_api, monkeypatch, demo_mode, process_id):
    monkeypatch.setattr(config, "DEMO_MODE", demo_mode)
    isolated_api.login_as("WORKER")
    isolated_api.db.get.return_value = SimpleNamespace(process_id=process_id)
    isolated_api.db.scalar.return_value = None

    def refresh_action(action):
        action.action_id = 21
        action.performed_at = dt.datetime(2026, 11, 10, tzinfo=dt.timezone.utc)

    isolated_api.db.refresh.side_effect = refresh_action
    # 메모는 영어로 저장되고(11-16) 응답은 계정 언어로 번역된다 — 번역 캐시 조회는 DB 대역이 못 하니 저장 글 그대로
    monkeypatch.setattr(
        memo_translation,
        "localize",
        lambda _db, actions, _lang: {a.action_id: (a.content, a.content_language) for a in actions},
    )
    response = isolated_api.client.post(
        "/api/inspections/11/actions", json={"content": "테스트 조치"}
    )
    if process_id == 1:
        assert response.status_code == 201
        assert response.json()["performed_by"] == 1
        assert response.json()["content"] == "en:테스트 조치"
        isolated_api.db.add.assert_called_once()
        isolated_api.db.commit.assert_called_once()
    else:
        assert response.status_code == 403
        isolated_api.db.add.assert_not_called()
        isolated_api.db.commit.assert_not_called()
    isolated_api.judge.assert_not_called()
