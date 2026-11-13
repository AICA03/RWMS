"""보고서 5종 + 초안 저장 (10-21 · API_REQUESTS.md 2절). 구역 제목·문장은 최종 HTML 의 buildSections 와 같다.

더미 모델은 HOLD 를 내므로 결함 빈도는 0 이고, 문장의 "없음" 갈래가 나온다. LLM 은 conftest `_no_llm` 이 None 으로
둔다 — 11-06 까지 이 파일에 같은 이름의 fixture(키 환경변수만 지움)가 있어 그것을 가렸고, .env 에 OpenAI 키가
생기자 테스트가 실제 LLM 을 불렀다.
"""

from __future__ import annotations

import datetime as dt

from conftest import login_as as _client

TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()


def _make(people) -> int:
    r = _client(people, "manager").post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    people["inspections"].append(r.json()["inspection_id"])
    return r.json()["inspection_id"]


def _keep(people, r) -> dict:
    assert r.status_code == 201, r.text
    people["reports"].append(r.json()["report_id"])
    return r.json()


def test_quality_report_has_html_sections_and_citations(people):
    iid = _make(people)
    m = _client(people, "manager")
    out = _keep(
        people,
        m.post(
            "/api/reports/quality",
            json={
                "period_from": TODAY,
                "period_to": TODAY,
                "process_id": people["p_mine"],
                "inspection_ids": [iid],
            },
        ),
    )
    assert out["report_type"] == "QUALITY" and out["process_id"] == people["p_mine"]
    assert [s["title"] for s in out["sections"]] == [
        "01 품질 현황 요약",
        "02 주요 결함 및 공정 현황",
        "03 기간별 품질 추세",
        "04 주요 변화 및 검토 의견",
    ]
    assert "판단 보류" in out["sections"][0]["text"] and "결함률은" in out["sections"][0]["text"]
    assert iid in out["sections"][0]["evidence"]
    assert out["draft_content"].startswith("01 품질 현황 요약\n")
    assert any(c.get("inspection_id") == iid for c in out["citations"])
    assert out["params"] == {"inspection_ids": [iid], "draft_source": "sections", "basis": "final"}
    assert m.get(f"/api/reports/{out['report_id']}").json()["sections"] == out["sections"]


def test_performance_report_judges_against_target(people):
    _make(people)
    m = _client(people, "manager")
    body = {"period_from": TODAY, "period_to": TODAY, "process_id": people["p_mine"]}
    with_target = _keep(
        people, m.post("/api/reports/performance", json={**body, "params": {"target_rate": 5}})
    )
    assert with_target["report_type"] == "PERFORMANCE"
    assert with_target["sections"][0]["title"] == "01 공정 불량률 목표·실적"
    assert "목표 5% 이내" in with_target["sections"][0]["text"]
    assert with_target["params"]["target_rate"] == 5
    no_target = _keep(people, m.post("/api/reports/performance", json=body))
    assert "[확인 필요]" in no_target["sections"][0]["text"]
    assert len(no_target["sections"]) == 4


def test_change_report_compares_before_and_after(people):
    _make(people)
    at = dt.datetime.now(dt.timezone.utc).isoformat()
    _make(people)
    m = _client(people, "manager")
    out = _keep(
        people,
        m.post(
            "/api/reports/change",
            json={
                "process_id": people["p_mine"],
                "params": {"change_at": at, "change_note": "와이어 로트 교체"},
            },
        ),
    )
    assert out["report_type"] == "CHANGE"
    assert [s["title"] for s in out["sections"]] == [
        "01 변동 내용",
        "02 변경 전후 비교",
        "03 검토 의견",
    ]
    assert "와이어 로트 교체" in out["sections"][0]["text"]
    assert (
        "변경 전 1건 / 변경 후 1건" in out["sections"][0]["text"]
        or "변경 후 1건" in out["sections"][0]["text"]
    )
    assert "불량률 |" in out["sections"][1]["text"]
    assert out["params"]["change_note"] == "와이어 로트 교체"
    # 변경 전 10건은 시연 데이터까지 거슬러 가므로 시작일은 오늘보다 이르거나 같다
    assert out["period_from"] <= TODAY and out["period_to"] == TODAY


def test_issue_reports_need_targets_in_scope(people):
    w = _client(people, "worker")
    a, b = _make(people), _make(people)
    m = _client(people, "manager")
    ncr = _keep(people, m.post("/api/reports/nonconformance", json={"inspection_ids": [a, b]}))
    assert ncr["report_type"] == "NONCONFORMANCE" and len(ncr["sections"]) == 6
    assert f"W-{a}" in ncr["sections"][0]["text"] and "RH" in ncr["sections"][0]["text"]
    assert "조치 기록이 없는 건은 2건" in ncr["sections"][5]["text"]
    assert ncr["params"] == {"inspection_ids": [a, b], "draft_source": "sections", "basis": "final"}

    notice = _keep(people, m.post("/api/reports/notice", json={"inspection_ids": [a]}))
    assert notice["report_type"] == "NOTICE" and len(notice["sections"]) == 5
    assert "발신: 품질관리 담당자 관리자" in notice["sections"][0]["text"]
    assert f"W-{a}: 판단 보류" in notice["sections"][2]["text"]

    assert m.post("/api/reports/notice", json={"inspection_ids": []}).status_code == 422
    assert m.post("/api/reports/notice", json={"inspection_ids": [999999999]}).status_code == 404
    assert w.post("/api/reports/nonconformance", json={"inspection_ids": [a]}).status_code == 403


def test_draft_can_be_saved_until_confirmed(people):
    _make(people)
    m = _client(people, "manager")
    out = _keep(
        people, m.post("/api/reports/quality", json={"period_from": TODAY, "period_to": TODAY})
    )
    rid = out["report_id"]
    edited = [{**out["sections"][0], "text": "고친 요약"}] + out["sections"][1:]
    r = m.patch(f"/api/reports/{rid}", json={"draft_content": "고친 전문", "sections": edited})
    assert r.status_code == 200, r.text
    assert (
        r.json()["draft_content"] == "고친 전문" and r.json()["sections"][0]["text"] == "고친 요약"
    )
    assert (
        m.patch(f"/api/reports/{rid}/confirm", json={"final_content": "확정본"}).status_code == 200
    )
    assert m.patch(f"/api/reports/{rid}", json={"draft_content": "또 고침"}).status_code == 409
    assert m.patch("/api/reports/999999999", json={"draft_content": "x"}).status_code == 404
    assert (
        _client(people, "worker")
        .patch(f"/api/reports/{rid}", json={"draft_content": "x"})
        .status_code
        == 403
    )


def test_nonconformance_uses_closest_knowhow_first(people):
    """05 재발방지 대책은 결함 코드가 같은 현장 지식 중 글이 가장 비슷한 것부터 (11-03, 벡터 검색)."""
    from sqlalchemy import select

    from app.db.models import Knowhow
    from app.db.session import SessionLocal

    iid = _make(people)
    with SessionLocal() as s:
        from app.db.models import InspectionDefect

        s.add(
            InspectionDefect(
                inspection_id=iid, defect_code="C01", probability=0.9, is_over_threshold=True
            )
        )
        s.commit()
    m = _client(people, "manager")
    for title, content in [
        ("지그 점검", "지그 재고정과 루트 갭 재측정"),
        ("기공 노즐 청소", "기공 발생 시 노즐 청소 뒤 재용접"),
    ]:
        assert (
            m.post(
                "/api/knowhow", json={"title": title, "content": content, "defect_codes": ["C01"]}
            ).status_code
            == 201
        )
    with SessionLocal() as s:
        assert all(
            k.embedding is not None
            for k in s.scalars(select(Knowhow).where(Knowhow.author_id == people["ids"]["manager"]))
        )

    out = _keep(people, m.post("/api/reports/nonconformance", json={"inspection_ids": [iid]}))

    prevention = out["sections"][4]["text"]
    assert prevention.startswith("기공 노즐 청소:"), prevention
    assert any(c["source_type"] == "KNOWHOW" for c in out["citations"])


def test_draft_can_be_deleted_until_confirmed(people):
    """DELETE /api/reports/{id} (11-11, 이슈 168) — 초안만, 확정본은 409. 권한은 조회·확정과 같다."""
    _make(people)
    m, w, o = _client(people, "manager"), _client(people, "worker"), _client(people, "other")
    body = {"period_from": TODAY, "period_to": TODAY}
    quality = _keep(people, m.post("/api/reports/quality", json=body))["report_id"]
    kept = _keep(people, m.post("/api/reports/quality", json=body))["report_id"]
    handover = _keep(people, w.post("/api/reports/handover"))["report_id"]

    # 작업자: 보고서 5종은 403, 다른 공정 인수인계는 404, 자기 공정 인수인계 초안은 지운다
    assert w.delete(f"/api/reports/{quality}").status_code == 403
    assert o.delete(f"/api/reports/{handover}").status_code == 404
    r = w.delete(f"/api/reports/{handover}")
    assert r.status_code == 204 and r.content == b""
    assert w.get(f"/api/reports/{handover}").status_code == 404

    # 관리자: 초안 삭제 → 목록·상세에서 사라진다. 없는 것은 404
    assert m.delete(f"/api/reports/{quality}").status_code == 204
    assert m.get(f"/api/reports/{quality}").status_code == 404
    assert quality not in {x["report_id"] for x in m.get("/api/reports").json()}
    assert m.delete(f"/api/reports/{quality}").status_code == 404

    # 확정본은 지울 수 없다
    assert (
        m.patch(f"/api/reports/{kept}/confirm", json={"final_content": "확정"}).status_code == 200
    )
    assert m.delete(f"/api/reports/{kept}").status_code == 409
    assert m.get(f"/api/reports/{kept}").status_code == 200
