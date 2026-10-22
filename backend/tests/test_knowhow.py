"""현장 지식(FR-07·FR-09) 수정·삭제와 작성자 이름 — frontend/API_REQUESTS.md 1절 (10-21).

본인 글 또는 관리자만 고치고 지운다. 작성자 이름은 응답에 실리고, 작업자도
`/api/users/names` 로 이름 목록을 읽을 수 있다 (조치·호출의 `performed_by` 표시용).
"""

from __future__ import annotations

from conftest import login_as as _client

BODY = {
    "title": "기공 발생 시 가스 유량 점검",
    "content": "가스 유량을 올리고 모재 표면을 정리한 뒤 작업함.",
    "conditions": {"source": "W-1042", "gas": "18 → 20 L/min", "result": "done"},
    "defect_codes": ["C01"],
}


def _create(people, who="worker") -> dict:
    r = _client(people, who).post("/api/knowhow", json=BODY)
    assert r.status_code == 201, r.text
    return r.json()


def test_out_carries_author_name(people):
    k = _create(people)
    assert k["author_name"] == "담당"
    listed = next(
        x
        for x in _client(people, "other").get("/api/knowhow").json()
        if x["knowhow_id"] == k["knowhow_id"]
    )
    assert listed["author_name"] == "담당"
    assert listed["conditions"]["gas"] == "18 → 20 L/min"


def test_author_edits_own_knowhow(people):
    k = _create(people)
    w = _client(people, "worker")
    r = w.patch(
        f"/api/knowhow/{k['knowhow_id']}",
        json={**BODY, "title": "고친 제목", "defect_codes": ["C01", "C02"]},
    )
    assert r.status_code == 200, r.text
    assert r.json()["title"] == "고친 제목"
    assert r.json()["defect_codes"] == ["C01", "C02"]
    assert r.json()["author_id"] == people["ids"]["worker"]
    assert (
        w.patch(
            f"/api/knowhow/{k['knowhow_id']}", json={**BODY, "defect_codes": ["C10"]}
        ).status_code
        == 422
    )


def test_other_worker_cannot_edit_or_delete_but_manager_can(people):
    k = _create(people)
    o = _client(people, "other")
    assert o.patch(f"/api/knowhow/{k['knowhow_id']}", json=BODY).status_code == 403
    assert o.delete(f"/api/knowhow/{k['knowhow_id']}").status_code == 403
    m = _client(people, "manager")
    assert (
        m.patch(
            f"/api/knowhow/{k['knowhow_id']}", json={**BODY, "title": "관리자 수정"}
        ).status_code
        == 200
    )
    assert m.delete(f"/api/knowhow/{k['knowhow_id']}").status_code == 204
    assert m.delete(f"/api/knowhow/{k['knowhow_id']}").status_code == 404
    assert all(x["knowhow_id"] != k["knowhow_id"] for x in m.get("/api/knowhow").json())


def test_author_deletes_own_knowhow(people):
    k = _create(people)
    assert _client(people, "worker").delete(f"/api/knowhow/{k['knowhow_id']}").status_code == 204


def test_everyone_can_read_user_names_without_secrets(people):
    r = _client(people, "worker").get("/api/users/names")
    assert r.status_code == 200
    rows = {u["user_id"]: u for u in r.json()}
    assert rows[people["ids"]["manager"]]["name"] == "관리자"
    assert set(rows[people["ids"]["worker"]].keys()) == {"user_id", "login_id", "name"}
