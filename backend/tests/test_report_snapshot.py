"""보고서가 만들어진 순간의 값 — `params.snapshot` (11-24, 프론트 요청).

보고서 본문은 만든 순간의 판정으로 쓰이는데 화면의 그래프는 지금 판정으로 다시 그려서, 그 사이 판정이 바뀌면
둘이 어긋났다 (R-28: 본문 결함 258건 · 그래프 259건 — 만든 뒤 판정 한 건이 정상 → 결함으로 바뀜).
만든 순간의 건수와 판정별 값을 보고서에 함께 남겨, 화면이 그 값으로 그릴 수 있게 한다.
"""

from __future__ import annotations

from conftest import login_as
from test_history_filters import _action
from test_reports import TODAY, _keep, _make


def test_report_keeps_the_numbers_it_was_written_with(people):
    a, b = _make(people), _make(people)  # 더미 모델 — 둘 다 판단 보류, 조치 없음
    m = login_as(people, "manager")
    side = m.get(f"/api/inspections/{a}").json()["side"]
    body = {"period_from": TODAY, "period_to": TODAY, "process_id": people["p_mine"]}

    first = _keep(people, m.post("/api/reports/quality", json=body))
    snap = first["params"]["snapshot"]
    rows = {r["inspection_id"]: r for r in snap["rows"]}
    assert {a, b} <= set(rows)
    assert rows[a] == {
        "inspection_id": a,
        "status": "HOLD",
        "date": TODAY,
        "side": side,
        "defects": [],
        "action_status": "wait",
    }
    assert snap["total"] == len(snap["rows"])
    assert snap["normal"] + snap["defect"] + snap["hold"] == snap["total"]
    assert snap["defect_rate"] == round(snap["defect"] / snap["total"] * 100, 1)

    # 보고서를 만든 뒤 작업자가 판정을 정상으로 바꾼다
    _action(login_as(people, "worker"), a, "[판정:정상] 확인함")

    rid = first["report_id"]
    assert m.get(f"/api/reports/{rid}").json()["params"]["snapshot"] == snap, (
        "만든 순간의 값 그대로"
    )
    listed = next(r for r in m.get("/api/reports").json() if r["report_id"] == rid)
    assert listed["params"]["snapshot"] == snap, "목록 응답에도 같은 값"

    # 지금 다시 만들면 바뀐 판정이 들어간다
    second = _keep(people, m.post("/api/reports/quality", json=body))["params"]["snapshot"]
    now = {r["inspection_id"]: r for r in second["rows"]}
    assert (now[a]["status"], now[a]["action_status"]) == ("NORMAL", "done")
    assert (now[b]["status"], now[b]["action_status"]) == ("HOLD", "wait")
    assert second["normal"] == snap["normal"] + 1 and second["hold"] == snap["hold"] - 1


def test_every_report_type_carries_a_snapshot_and_edits_keep_it(people):
    a = _make(people)
    m = login_as(people, "manager")

    issue = _keep(people, m.post("/api/reports/nonconformance", json={"inspection_ids": [a]}))
    snap = issue["params"]["snapshot"]
    assert [r["inspection_id"] for r in snap["rows"]] == [a] and snap["total"] == 1
    assert issue["params"]["inspection_ids"] == [a], "기존 값은 그대로"

    perf = _keep(
        people,
        m.post(
            "/api/reports/performance",
            json={"period_from": TODAY, "period_to": TODAY, "params": {"target_rate": 5}},
        ),
    )
    assert perf["params"]["target_rate"] == 5 and perf["params"]["snapshot"]["total"] >= 1

    edited = m.patch(f"/api/reports/{issue['report_id']}", json={"draft_content": "고친 전문"})
    assert edited.status_code == 200 and edited.json()["params"]["snapshot"] == snap
