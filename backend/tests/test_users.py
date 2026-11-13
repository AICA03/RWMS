"""근무자 관리(S-11 · FR-26) — 관리자만, 담당 공정 편집, 세션은 옛 담당 유지."""

from __future__ import annotations

from conftest import login_as as _client
from sqlalchemy import select


def test_worker_cannot_see_or_edit_users(people):
    w = _client(people, "worker")
    assert w.get("/api/users").status_code == 403
    assert (
        w.patch(f"/api/users/{people['ids']['other']}", json={"process_ids": []}).status_code == 403
    )


def test_processes_are_visible_to_anyone_logged_in(people):
    """공정 = RH · LH 2행, process_id 1 = RH · 2 = LH (11-10, 소민 14절 R1)."""
    procs = _client(people, "worker").get("/api/processes").json()
    assert [(p["process_id"], p["code"]) for p in procs] == [(1, "RH"), (2, "LH")]
    assert all("line_code" not in p and "process_no" not in p for p in procs)


def test_manager_lists_users_without_password_hash(people):
    users = _client(people, "manager").get("/api/users").json()
    mine = next(u for u in users if u["user_id"] == people["ids"]["worker"])
    assert mine["process_ids"] == [people["p_mine"]]
    assert "password_hash" not in mine and "password" not in mine


def test_manager_edits_process_ids_and_rejects_unknown_process(people):
    """작업자 담당은 정확히 하나(RH 또는 LH) — 둘·빈 값은 422 (11-10, R4)."""
    m = _client(people, "manager")
    uid = people["ids"]["worker"]
    r = m.patch(f"/api/users/{uid}", json={"process_ids": [people["p_other"]]})
    assert r.status_code == 200
    assert r.json()["process_ids"] == [people["p_other"]]
    two = m.patch(f"/api/users/{uid}", json={"process_ids": [people["p_other"], people["p_mine"]]})
    assert two.status_code == 422
    assert m.patch(f"/api/users/{uid}", json={"process_ids": []}).status_code == 422
    assert m.patch(f"/api/users/{uid}", json={"process_ids": [999999]}).status_code == 422
    assert m.patch("/api/users/999999", json={"process_ids": []}).status_code == 404
    # 관리자 계정에 담당을 붙이려 하면 422 (전체가 기본)
    mid = people["ids"]["manager"]
    assert m.patch(f"/api/users/{mid}", json={"process_ids": [people["p_mine"]]}).status_code == 422


def test_manager_creates_worker_account(people):
    """계정 발급 (10-13): 관리자만 · 사번 8자리 · 공정 검증 · 중복 409 · 만든 계정으로 로그인."""
    import secrets

    from fastapi.testclient import TestClient
    from sqlalchemy import delete

    from app.db.models import AppUser, UserSession
    from app.db.session import SessionLocal
    from app.main import create_app

    login_id = "2029" + secrets.token_hex(2)[:4].translate(str.maketrans("abcdef", "012345"))
    body = {
        "login_id": login_id,
        "name": "신규",
        "password": "pw-" + secrets.token_hex(3),
        "process_ids": [people["p_mine"]],
    }
    try:
        assert _client(people, "worker").post("/api/users", json=body).status_code == 403
        m = _client(people, "manager")
        assert m.post("/api/users", json={**body, "login_id": "W0001"}).status_code == 422
        assert m.post("/api/users", json={**body, "process_ids": [999999]}).status_code == 422
        r = m.post("/api/users", json=body)
        assert r.status_code == 201, r.text
        assert r.json()["role"] == "WORKER" and r.json()["process_ids"] == [people["p_mine"]]
        assert "password" not in r.json() and "password_hash" not in r.json()
        assert m.post("/api/users", json=body).status_code == 409
        c = TestClient(create_app())
        assert (
            c.post(
                "/api/auth/login", json={"login_id": login_id, "password": body["password"]}
            ).status_code
            == 200
        )
    finally:
        with SessionLocal() as s:
            uid = s.scalar(select(AppUser.user_id).where(AppUser.login_id == login_id))
            if uid is not None:
                s.execute(delete(UserSession).where(UserSession.user_id == uid))
                s.execute(delete(AppUser).where(AppUser.user_id == uid))
                s.commit()


def test_editing_does_not_change_a_live_session(people):
    """설계서 3.11 — 근무 중 담당이 바뀌면 재로그인해야 반영된다."""
    w = _client(people, "worker")
    before = w.get("/api/auth/me").json()["process_ids"]
    _client(people, "manager").patch(
        f"/api/users/{people['ids']['worker']}", json={"process_ids": [people["p_other"]]}
    )
    assert w.get("/api/auth/me").json()["process_ids"] == before
    # 새로 로그인하면 바뀐 담당
    assert _client(people, "worker").get("/api/auth/me").json()["process_ids"] == [
        people["p_other"]
    ]


def test_allowed_languages_bound_language_for_manager_and_self(people):
    """작업자 언어 (10-28 · API_REQUESTS.md 7·10절): 허용 언어 밖이면 422, 언어만 보내도 담당은 그대로."""
    m = _client(people, "manager")
    w = _client(people, "worker")
    uid = people["ids"]["worker"]

    me = w.get("/api/auth/me").json()
    assert me["language"] == "ko" and me["allowed_languages"] == ["ko"]

    assert m.patch(f"/api/users/{uid}", json={"language": "th"}).status_code == 422
    assert m.patch(f"/api/users/{uid}", json={"allowed_languages": ["ko", "xx"]}).status_code == 422
    assert (
        m.patch(f"/api/users/{uid}", json={"allowed_languages": ["th"]}).status_code == 422
    )  # ko 가 빠짐
    r = m.patch(
        f"/api/users/{uid}", json={"allowed_languages": ["ko", "th", "km"], "language": "th"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["allowed_languages"] == ["ko", "th", "km"] and r.json()["language"] == "th"
    assert r.json()["process_ids"] == [people["p_mine"]]  # 언어만 보냈으니 담당은 그대로

    assert w.patch("/api/users/me", json={"language": "si"}).status_code == 422
    assert w.patch("/api/users/me", json={"language": "km"}).status_code == 200
    me = w.get("/api/auth/me").json()
    assert me["language"] == "km" and me["allowed_languages"] == ["ko", "th", "km"]


def test_change_my_password(people):
    """비밀번호 변경 (10-28 · 9절): 틀리면 400, 짧으면 422, 바꾼 뒤 옛 비밀번호 로그인 401."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    w = _client(people, "worker")
    new_pw = "new-" + people["pw"]
    assert (
        w.post(
            "/api/users/me/password", json={"current_password": "wrong", "new_password": new_pw}
        ).status_code
        == 400
    )
    assert (
        w.post(
            "/api/users/me/password", json={"current_password": people["pw"], "new_password": "abc"}
        ).status_code
        == 422
    )
    r = w.post(
        "/api/users/me/password", json={"current_password": people["pw"], "new_password": new_pw}
    )
    assert r.status_code == 204, r.text
    assert w.get("/api/auth/me").status_code == 200  # 기존 세션은 그대로

    login = people["logins"]["worker"]
    fresh = TestClient(create_app())
    assert (
        fresh.post(
            "/api/auth/login", json={"login_id": login, "password": people["pw"]}
        ).status_code
        == 401
    )
    assert (
        fresh.post("/api/auth/login", json={"login_id": login, "password": new_pw}).status_code
        == 200
    )


def test_manager_may_pick_any_supported_language(people):
    """관리자는 화면 언어 6종 전부 허용 (11-02 결정, 프론트 workerLanguages.ts 와 같음). 작업자는 종전대로."""
    from app.services.languages import SUPPORTED_LANGUAGES

    m = _client(people, "manager")
    me = m.get("/api/auth/me").json()
    assert me["allowed_languages"] == list(SUPPORTED_LANGUAGES)
    r = m.patch("/api/users/me", json={"language": "en"})
    assert r.status_code == 200, r.text
    assert r.json()["language"] == "en"
    assert m.patch("/api/users/me", json={"language": "ko"}).status_code == 200  # 원복
    w = _client(people, "worker")
    assert w.patch("/api/users/me", json={"language": "en"}).status_code == 422, (
        "작업자는 허용 언어 안에서만"
    )
