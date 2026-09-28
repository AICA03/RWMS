"""근무자 관리(S-11 · FR-26) — 관리자만, 담당 공정 편집, 세션은 옛 담당 유지."""

from __future__ import annotations

from conftest import login_as as _client


def test_worker_cannot_see_or_edit_users(people):
    w = _client(people, "worker")
    assert w.get("/api/users").status_code == 403
    assert (
        w.patch(f"/api/users/{people['ids']['other']}", json={"process_ids": []}).status_code == 403
    )


def test_processes_are_visible_to_anyone_logged_in(people):
    procs = _client(people, "worker").get("/api/processes").json()
    assert len(procs) >= 6
    assert {p["line_code"] for p in procs} == {"A", "B"}
    assert all("process_no" in p for p in procs)


def test_manager_lists_users_without_password_hash(people):
    users = _client(people, "manager").get("/api/users").json()
    mine = next(u for u in users if u["user_id"] == people["ids"]["worker"])
    assert mine["process_ids"] == [people["p_mine"]]
    assert "password_hash" not in mine and "password" not in mine


def test_manager_edits_process_ids_and_rejects_unknown_process(people):
    m = _client(people, "manager")
    uid = people["ids"]["worker"]
    r = m.patch(f"/api/users/{uid}", json={"process_ids": [people["p_other"], people["p_mine"]]})
    assert r.status_code == 200
    assert r.json()["process_ids"] == sorted([people["p_mine"], people["p_other"]])
    assert m.patch(f"/api/users/{uid}", json={"process_ids": [999999]}).status_code == 422
    assert m.patch("/api/users/999999", json={"process_ids": []}).status_code == 404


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
