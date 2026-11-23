"""ReportAgent — LLM 글을 초안으로 쓸지 거를지 (성우 리뷰 1·2, 11-10 강화).

11-23 보고서 인수인계를 없애며 `test_handover.py` 에 있던 공통 검사를 품질 보고서로 옮겼다.
conftest 가 LLM 을 None 으로 두고, 여기서만 가짜 LLM 으로 덮어쓴다.
"""

from __future__ import annotations

import datetime as dt

from conftest import login_as

from app.services import llm, report_agent

TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()


def _inspection(people) -> int:
    r = login_as(people, "manager").post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    people["inspections"].append(r.json()["inspection_id"])
    return r.json()["inspection_id"]


def _quality(people) -> dict:
    r = login_as(people, "manager").post(
        "/api/reports/quality", json={"period_from": TODAY, "period_to": TODAY}
    )
    assert r.status_code == 201, r.text
    people["reports"].append(r.json()["report_id"])
    return r.json()


def test_report_uses_llm_text_when_grounded(people, monkeypatch):
    iid = _inspection(people)
    seen = {}

    def fake(prompt, **kw):
        # LLM 글은 구역 제목·작업 ID·표시를 다 지켜야 채택된다 — 자료 전문 앞에 한 문장을 얹는다
        seen["prompt"] = prompt
        body = prompt.split("<자료>\n", 1)[1].rsplit("\n</자료>", 1)[0]
        return f"이번 기간은 W-{iid} 를 먼저 보십시오.\n\n{body}"

    monkeypatch.setattr(llm, "complete", fake)

    out = _quality(people)

    assert out["draft_content"].startswith(f"이번 기간은 W-{iid} 를 먼저 보십시오.")
    assert out["params"]["draft_source"] == "llm"
    assert out["sections"][0]["title"] in seen["prompt"], "구역 전문이 프롬프트에 들어간다"


def test_report_rejects_llm_text_that_drops_a_section(people, monkeypatch):
    _inspection(people)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: "요약만 씁니다. 나머지는 생략.")

    out = _quality(people)

    assert out["draft_content"].startswith(out["sections"][0]["title"] + "\n")
    assert out["params"]["draft_source"] == "sections"


def test_report_rejects_llm_text_with_unknown_ids(people, monkeypatch):
    _inspection(people)

    def fake(prompt, **kw):
        body = prompt.split("<자료>\n", 1)[1].rsplit("\n</자료>", 1)[0]
        return f"W-999999 를 먼저 보세요.\n\n{body}"

    monkeypatch.setattr(llm, "complete", fake)

    out = _quality(people)

    assert out["params"]["draft_source"] == "sections", "근거에 없는 ID → 구역 전문으로"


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
        {"title": "04 조치", "text": "W-6 · 재용접"},
    ]
    good = "01 기간\nW-5 [확인 필요]\n04 조치\nW-6 재용접"
    assert report_agent.grounded(good, {5, 6}, sections) is True
    assert report_agent.grounded(good.replace("04 조치\n", ""), {5, 6}, sections) is False
    assert report_agent.grounded(good.replace("W-6", "W-5"), {5, 6}, sections) is False
    assert report_agent.grounded(good.replace("[확인 필요]", ""), {5, 6}, sections) is False
