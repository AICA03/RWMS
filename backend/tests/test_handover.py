"""인수인계 초안 (FR-25 · S-08 · 11-03) — POST /api/reports/handover.

구역 8개를 DB 근거로 만들고(결정적), LLM 은 그 구역을 글로 다듬을 뿐이다. LLM 이 근거에 없는
작업 ID 를 쓰면 그 글을 버리고 구역 전문으로 돌아간다. conftest 가 LLM 을 None 으로 둔다.
"""

from __future__ import annotations

import datetime as dt

from conftest import login_as
from sqlalchemy import select

from app.db.models import InspectionDefect, Process, Task
from app.db.session import SessionLocal
from app.services import llm, report_agent

TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()
TITLES = [
    "01 기간·범위",
    "02 근무 중 판정 요약",
    "03 반복 결함",
    "04 조치 기록",
    "05 효과 있었던 조치",
    "06 주의사항",
    "07 미처리 작업",
    "08 데이터 부족 항목",
]


def _inspection(people, client, codes: list[str]) -> int:
    r = client.post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    iid = r.json()["inspection_id"]
    people["inspections"].append(iid)
    with SessionLocal() as s:
        for code in codes:
            s.add(
                InspectionDefect(
                    inspection_id=iid, defect_code=code, probability=0.9, is_over_threshold=True
                )
            )
        s.commit()
    return iid


def _action(client, iid: int, content: str, result: str | None = None) -> None:
    body = {"content": content}
    if result:
        body["result_status"] = result
    r = client.post(f"/api/inspections/{iid}/actions", json=body)
    assert r.status_code == 201, r.text


def _complete_task(iid: int) -> None:
    with SessionLocal() as s:
        task = s.scalar(select(Task).where(Task.inspection_id == iid))
        task.completed_at = dt.datetime.now(dt.timezone.utc)
        task.completed_by = task.acknowledged_by
        s.commit()


def _keep(people, r) -> dict:
    assert r.status_code == 201, r.text
    people["reports"].append(r.json()["report_id"])
    return r.json()


def test_handover_without_body_covers_today_and_has_eight_sections(people):
    w = login_as(people, "worker")
    _inspection(people, w, ["C01"])

    out = _keep(people, login_as(people, "manager").post("/api/reports/handover"))

    assert out["report_type"] == "HANDOVER"
    assert [s["title"] for s in out["sections"]] == TITLES
    assert out["period_to"] == TODAY and out["period_from"] <= TODAY
    assert out["process_id"] is None and out["params"]["scope"] == "전체"
    assert out["draft_content"].startswith("01 기간·범위\n")


def test_handover_sections_are_built_from_records(people):
    w = login_as(people, "worker")
    a = _inspection(people, w, ["C01"])  # 조치 → 재검사 정상 = 효과 있음
    _action(w, a, "[판정:결함] 노즐 청소 후 재용접", "NORMAL")
    b = _inspection(people, w, ["C01"])  # 조치했지만 재검사 결과 없음
    _action(w, b, "[판정:결함] 가스 유량 상향")
    c = _inspection(people, w, ["C09"])  # 조치 없음 → 미처리
    _complete_task(a)
    m = login_as(people, "manager")
    assert (
        m.post(
            "/api/knowhow",
            json={
                "title": "기공 대응",
                "content": "노즐 청소",
                "defect_codes": ["C01"],
                "conditions": {"caution": "용접 전 노즐 스패터 확인"},
            },
        ).status_code
        == 201
    )

    out = _keep(
        people,
        m.post(
            "/api/reports/handover",
            json={"period_from": TODAY, "period_to": TODAY, "process_id": people["p_mine"]},
        ),
    )
    text = {s["title"]: s["text"] for s in out["sections"]}

    # 더미 모델은 HOLD. a·b 는 "[판정:결함]" 조치로 확정 결함 — 통계 basis=final 과 같은 기준 (결정 C)
    assert "정상 0건, 결함 2건, 판단 보류 1건" in text["02 근무 중 판정 요약"]
    assert "기공 2건" in text["03 반복 결함"]
    assert f"W-{a}" in text["04 조치 기록"] and "노즐 청소 후 재용접" in text["04 조치 기록"]
    assert "재검사 정상" in text["04 조치 기록"]
    assert "기공: 1/2건" in text["05 효과 있었던 조치"] and "50%" in text["05 효과 있었던 조치"]
    assert "용접 전 노즐 스패터 확인" in text["06 주의사항"]
    assert f"W-{c}" in text["07 미처리 작업"] and f"W-{a}" not in text["07 미처리 작업"]
    assert f"W-{b}" in text["07 미처리 작업"], "조치했어도 TASK 가 열려 있으면 승계 대상"
    assert "재검사 결과가 없는 조치 1건" in text["08 데이터 부족 항목"]
    assert "조치 기록이 없는 결함·보류 1건" in text["08 데이터 부족 항목"]
    assert out["process_id"] == people["p_mine"]
    cited = {c["inspection_id"] for c in out["citations"] if c["source_type"] == "INSPECTION"}
    assert {a, b, c} <= cited
    assert any(c["source_type"] == "KNOWHOW" for c in out["citations"])


def test_handover_uses_llm_text_when_grounded(people, monkeypatch):
    w = login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])
    seen = {}

    def fake(prompt, **kw):
        # LLM 글은 구역 제목·작업 ID·표시를 다 지켜야 채택된다 (11-10 강화) — 자료 전문 앞에 한 문장을 얹는다
        seen["prompt"] = prompt
        body = prompt.split("<자료>\n", 1)[1].rsplit("\n</자료>", 1)[0]
        return f"다음 근무자는 W-{iid} 부터 확인하세요.\n\n{body}"

    monkeypatch.setattr(llm, "complete", fake)

    out = _keep(people, login_as(people, "manager").post("/api/reports/handover"))

    assert out["draft_content"].startswith(f"다음 근무자는 W-{iid} 부터 확인하세요.")
    assert out["params"]["draft_source"] == "llm"
    assert "07 미처리 작업" in seen["prompt"], "구역 전문이 프롬프트에 들어간다"
    assert [s["title"] for s in out["sections"]] == TITLES, "구역은 LLM 과 무관하게 남는다"


def test_handover_rejects_llm_text_that_drops_a_section_or_task(people, monkeypatch):
    """성우 리뷰 1 — 구역이 빠지거나 미처리 작업 ID 가 빠진 글은 못 쓴다."""
    w = login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])
    monkeypatch.setattr(llm, "complete", lambda *a, **k: f"W-{iid} 만 보면 됩니다. 나머지는 생략.")

    out = _keep(people, login_as(people, "manager").post("/api/reports/handover"))

    assert out["draft_content"].startswith("01 기간·범위\n")
    assert out["params"]["draft_source"] == "sections"


def test_handover_rejects_llm_text_with_unknown_ids(people, monkeypatch):
    w = login_as(people, "worker")
    _inspection(people, w, ["C01"])
    monkeypatch.setattr(llm, "complete", lambda *a, **k: "W-999999 를 먼저 보세요.")

    out = _keep(people, login_as(people, "manager").post("/api/reports/handover"))

    assert out["draft_content"].startswith("01 기간·범위\n"), "근거에 없는 ID → 구역 전문으로"


def test_handover_uses_final_judgement_like_stats(people):
    """[판정:정상] 으로 확정된 건은 정상으로 세고 반복 결함에서 빠진다 — 통계 basis=final 과 같은 숫자 (11-10 결정 C)."""
    w = login_as(people, "worker")
    a = _inspection(people, w, ["C01"])
    _action(w, a, "[판정:정상] 확인 결과 정상")
    _inspection(people, w, ["C09"])
    m = login_as(people, "manager")
    body = {"period_from": TODAY, "period_to": TODAY, "process_id": people["p_mine"]}
    out = _keep(people, m.post("/api/reports/handover", json=body))
    text = {s["title"]: s["text"] for s in out["sections"]}

    assert "정상 1건, 결함 0건, 판단 보류 1건" in text["02 근무 중 판정 요약"]
    assert "기공" not in text["03 반복 결함"] and "크레이터 균열 1건" in text["03 반복 결함"]
    assert out["params"]["basis"] == "final"
    st = m.get("/api/stats", params={"basis": "final", "process_id": people["p_mine"]}).json()
    assert (st["normal"], st["defect"], st["hold"]) == (1, 0, 1)


def test_worker_makes_handover_for_own_process_only(people):
    """US-16 "해당 공정 작업자 또는 관리자" — 작업자는 담당 공정으로 고정, 다른 공정·다른 보고서는 못 본다 (11-10 결정 B)."""
    w = login_as(people, "worker")
    _inspection(people, w, ["C01"])
    with SessionLocal() as s:
        code = s.get(Process, people["p_mine"]).code

    out = _keep(people, w.post("/api/reports/handover"))
    rid = out["report_id"]
    assert out["process_id"] == people["p_mine"] and out["params"]["scope"] == code
    assert (
        w.post("/api/reports/handover", json={"process_id": people["p_other"]}).status_code == 403
    )
    listed = w.get("/api/reports").json()
    assert rid in {r["report_id"] for r in listed}
    assert all(
        r["report_type"] == "HANDOVER" and r["process_id"] == people["p_mine"] for r in listed
    )
    assert w.get(f"/api/reports/{rid}").status_code == 200
    assert w.patch(f"/api/reports/{rid}", json={"draft_content": "고침"}).status_code == 200
    assert w.patch(f"/api/reports/{rid}/confirm", json={"final_content": "확정"}).status_code == 200

    o = login_as(people, "other")
    assert o.get(f"/api/reports/{rid}").status_code == 404
    assert rid not in {r["report_id"] for r in o.get("/api/reports").json()}
    m = login_as(people, "manager")
    q = _keep(
        people, m.post("/api/reports/quality", json={"period_from": TODAY, "period_to": TODAY})
    )
    assert w.get(f"/api/reports/{q['report_id']}").status_code == 403
    assert m.get(f"/api/reports/{rid}").status_code == 200


def test_grounded_accepts_only_known_ids():
    assert report_agent.grounded("W-12 와 W-7 을 보라", {12, 7}) is True
    assert report_agent.grounded("W-12 와 W-13", {12}) is False
    assert report_agent.grounded("ID 없는 글", set()) is True
    # 성우 리뷰 2 — 보통 글의 '#2' 나 'SW-300' 은 작업 ID 가 아니다
    assert report_agent.grounded("토치 #2 교체, 와이어 SW-300 사용", {12}) is True
    assert report_agent.ids_in("W-12, SW-300, #2, W 77, 작업 6795") == {12}
    # 구역을 주면 제목·ID·표시가 다 남아야 한다
    sections = [
        {"title": "01 기간", "text": "W-5 [확인 필요]"},
        {"title": "07 미처리 작업", "text": "W-6 · 새 알림"},
    ]
    good = "01 기간\nW-5 [확인 필요]\n07 미처리 작업\nW-6 확인 바람"
    assert report_agent.grounded(good, {5, 6}, sections) is True
    assert report_agent.grounded(good.replace("07 미처리 작업\n", ""), {5, 6}, sections) is False
    assert report_agent.grounded(good.replace("W-6", "W-5"), {5, 6}, sections) is False
    assert report_agent.grounded(good.replace("[확인 필요]", ""), {5, 6}, sections) is False
