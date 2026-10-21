"""근무 예정(근무자 관리 캘린더 · 10-21 · API_REQUESTS.md 3절).

관리자만 등록·삭제, 작업자는 본인 것만 조회, 같은 사람의 시간 겹침은 409.
시간 규칙은 최종 HTML 과 같다 (주간 퇴근 > 출근 · 야간 퇴근 ≤ 출근).
"""

from __future__ import annotations

from conftest import login_as as _client

DAY = "2026-11-03"


def _body(people, **over) -> dict:
    return {
        "user_id": people["ids"]["worker"],
        "date": DAY,
        "start": "09:00",
        "end": "18:00",
        "overnight": False,
        "task": "용접 품질 확인",
        **over,
    }


def test_manager_creates_and_worker_sees_only_own(people):
    m = _client(people, "manager")
    r = m.post("/api/shifts", json=_body(people))
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["start"] == "09:00" and out["end"] == "18:00" and out["overnight"] is False
    assert out["task"] == "용접 품질 확인" and out["date"] == DAY

    mine = _client(people, "worker").get(f"/api/shifts?date_from={DAY}&date_to={DAY}").json()
    assert [s["shift_id"] for s in mine] == [out["shift_id"]]
    assert _client(people, "other").get(f"/api/shifts?date_from={DAY}&date_to={DAY}").json() == []
    assert any(s["shift_id"] == out["shift_id"] for s in m.get("/api/shifts").json())
    # 기간 밖이면 안 나온다
    assert m.get("/api/shifts?date_from=2026-11-04").json() == [] or all(
        s["shift_id"] != out["shift_id"] for s in m.get("/api/shifts?date_from=2026-11-04").json()
    )


def test_worker_cannot_create_or_delete(people):
    w = _client(people, "worker")
    assert w.post("/api/shifts", json=_body(people)).status_code == 403
    assert w.delete("/api/shifts/1").status_code == 403


def test_time_rules_follow_the_html(people):
    m = _client(people, "manager")
    assert m.post("/api/shifts", json=_body(people, start="18:00", end="09:00")).status_code == 422
    assert m.post("/api/shifts", json=_body(people, start="09:00", end="09:00")).status_code == 422
    assert (
        m.post(
            "/api/shifts", json=_body(people, overnight=True, start="09:00", end="18:00")
        ).status_code
        == 422
    )
    assert m.post("/api/shifts", json=_body(people, start="9:00")).status_code == 422
    assert m.post("/api/shifts", json=_body(people, user_id=999999)).status_code == 404
    r = m.post("/api/shifts", json=_body(people, overnight=True, start="22:00", end="07:00"))
    assert r.status_code == 201, r.text
    assert r.json()["overnight"] is True


def test_overlap_is_409_for_same_person_only(people):
    m = _client(people, "manager")
    assert m.post("/api/shifts", json=_body(people)).status_code == 201
    assert m.post("/api/shifts", json=_body(people, start="17:00", end="20:00")).status_code == 409
    # 끝나는 시각에 바로 이어지는 일정은 겹치지 않는다
    assert m.post("/api/shifts", json=_body(people, start="18:00", end="20:00")).status_code == 201
    # 전날 야간 근무가 당일 아침까지 이어지면 당일 아침 일정과 겹친다
    assert (
        m.post(
            "/api/shifts",
            json=_body(people, date="2026-11-02", overnight=True, start="22:00", end="10:00"),
        ).status_code
        == 409
    )
    # 다른 사람은 같은 시간에 가능
    assert (
        m.post("/api/shifts", json=_body(people, user_id=people["ids"]["other"])).status_code == 201
    )


def test_manager_deletes(people):
    m = _client(people, "manager")
    sid = m.post("/api/shifts", json=_body(people)).json()["shift_id"]
    assert m.delete(f"/api/shifts/{sid}").status_code == 204
    assert m.delete(f"/api/shifts/{sid}").status_code == 404
