"""통계(S-01 · FR-10)와 이력 필터(FR-14). 라인 범위와 공정 범위가 다르게 걸리는지 본다."""

from __future__ import annotations

import datetime as dt

from conftest import login_as as _client
from sqlalchemy import select

from app.db.models import Inspection, InspectionDefect
from app.db.session import SessionLocal

TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()


def _make(people, client):
    r = client.post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    people["inspections"].append(r.json()["inspection_id"])
    return r.json()


def test_stats_default_is_today_and_counts_new_hold_with_pending_task(people):
    w = _client(people, "worker")
    before = w.get("/api/stats").json()
    _make(people, w)
    after = w.get("/api/stats").json()
    assert after["date_from"] == after["date_to"] == TODAY
    assert after["total"] == before["total"] + 1
    assert after["hold"] == before["hold"] + 1  # 더미 모델은 HOLD
    assert after["pending_tasks"] == before["pending_tasks"] + 1
    today = next(d for d in after["daily"] if d["date"] == TODAY)
    assert today["hold"] >= 1


def test_stats_are_line_scoped_and_manager_sees_all(people):
    """담당 작업자는 A라인, 타공정 작업자는 B라인 — 같은 판정이 한쪽에만 잡힌다."""
    w = _client(people, "worker")
    o_before = _client(people, "other").get("/api/stats").json()["total"]
    m_before = _client(people, "manager").get("/api/stats").json()["total"]
    _make(people, w)
    assert _client(people, "other").get("/api/stats").json()["total"] == o_before
    # 스트림 테스트의 스레드가 아직 행을 남기고 있을 수 있어 "이상"으로 본다
    assert _client(people, "manager").get("/api/stats").json()["total"] >= m_before + 1


def test_stats_rejects_reversed_period(people):
    r = _client(people, "worker").get("/api/stats?date_from=2026-09-30&date_to=2026-09-01")
    assert r.status_code == 422


def test_list_filters_status_defect_period_and_total_header(people):
    m = _client(people, "manager")
    r = m.get("/api/inspections?status=HOLD&limit=5")
    assert r.status_code == 200 and all(i["status"] == "HOLD" for i in r.json())
    assert int(r.headers["X-Total-Count"]) >= len(r.json())

    # 결함 코드 필터 — 시연 데이터에서 C01 이 임계값을 넘은 판정을 하나 찾아 대조한다
    with SessionLocal() as s:
        has_c01 = s.scalar(
            select(InspectionDefect.inspection_id)
            .where(InspectionDefect.defect_code == "C01", InspectionDefect.is_over_threshold)
            .limit(1)
        )
    if has_c01 is not None:
        r = m.get("/api/inspections?defect_code=C01&limit=200")
        ids = {i["inspection_id"] for i in r.json()}
        assert has_c01 in ids or int(r.headers["X-Total-Count"]) > 200
        assert all(
            any(d["defect_code"] == "C01" and d["is_over_threshold"] for d in i["defects"])
            for i in r.json()
        )

    r = m.get(f"/api/inspections?date_from={TODAY}&date_to={TODAY}&limit=200")
    assert all(i["inspected_at"][:10] >= "2026" for i in r.json())
    assert m.get("/api/inspections?status=BOGUS").status_code == 422
    assert m.get("/api/inspections?defect_code=C11").status_code == 200
    assert m.get("/api/inspections?defect_code=C12").status_code == 422


def test_list_process_filter_respects_scope(people):
    w = _client(people, "worker")
    insp = _make(people, w)
    mine = w.get(f"/api/inspections?process_id={people['p_mine']}&limit=200").json()
    assert insp["inspection_id"] in {i["inspection_id"] for i in mine}
    # 남의 공정을 찍어도 담당 범위가 먼저 걸려 아무것도 안 나온다
    assert w.get(f"/api/inspections?process_id={people['p_other']}").json() == []
    with SessionLocal() as s:
        assert s.get(Inspection, insp["inspection_id"]) is not None


def test_stats_filters_and_by_process(people):
    """10-21 · API_REQUESTS.md 4절 — line_code · process_id · user_id 필터와 공정별 집계."""
    m = _client(people, "manager")
    pid = people["p_mine"]

    def hold_of(res):
        return next((p["hold"] for p in res["by_process"] if p["process_id"] == pid), 0)

    before = m.get("/api/stats").json()
    _make(people, _client(people, "worker"))
    after = m.get("/api/stats").json()
    assert hold_of(after) == hold_of(before) + 1

    only = m.get(f"/api/stats?process_id={pid}").json()
    assert [p["process_id"] for p in only["by_process"]] == [pid]
    assert only["total"] == sum(p["normal"] + p["defect"] + p["hold"] for p in only["by_process"])

    line_a = m.get("/api/stats?line_code=A").json()
    assert line_a["total"] >= only["total"]
    assert m.get("/api/stats?line_code=C").status_code == 422

    by_user = m.get(f"/api/stats?user_id={people['ids']['worker']}").json()
    assert {p["process_id"] for p in by_user["by_process"]} <= {pid}
    assert m.get("/api/stats?user_id=999999").status_code == 404

    # 필터로 담당 범위를 넓힐 수는 없다 — A라인 작업자가 B라인을 찍어도 0
    assert _client(people, "worker").get("/api/stats?line_code=B").json()["total"] == 0


def test_stats_basis_final_counts_last_action_judgement(people):
    """basis=final (10-28 · API_REQUESTS.md 4절): 마지막 조치의 [판정:…] 이 있으면 그걸로 센다."""
    w = _client(people, "worker")
    assert w.get("/api/stats?basis=bogus").status_code == 422
    model0 = w.get("/api/stats").json()
    final0 = w.get("/api/stats?basis=final").json()
    insp = _make(people, w)  # 더미 모델은 HOLD
    iid = insp["inspection_id"]

    r = w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:정상] 재검사 정상"})
    assert r.status_code == 201, r.text
    model1 = w.get("/api/stats").json()
    final1 = w.get("/api/stats?basis=final").json()
    assert model1["hold"] == model0["hold"] + 1 and model1["normal"] == model0["normal"]
    assert final1["normal"] == final0["normal"] + 1 and final1["hold"] == final0["hold"]
    assert final1["total"] == final0["total"] + 1
    today = next(d for d in final1["daily"] if d["date"] == TODAY)
    assert today["normal"] >= 1
    proc = next(p for p in final1["by_process"] if p["process_id"] == people["p_mine"])
    assert proc["normal"] >= 1

    # 마지막 조치가 기준 — 결함으로 바꾸면 결함으로 센다
    assert (
        w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] 기공"}).status_code
        == 201
    )
    final2 = w.get("/api/stats?basis=final").json()
    assert final2["defect"] == final1["defect"] + 1 and final2["normal"] == final1["normal"] - 1

    # 표시 없는 조치(result_status) · 추가 검사 필요 → 보류
    assert (
        w.post(
            f"/api/inspections/{iid}/actions", json={"content": "[판정:추가 검사 필요] 다시"}
        ).status_code
        == 201
    )
    assert w.get("/api/stats?basis=final").json()["hold"] == final1["hold"] + 1
