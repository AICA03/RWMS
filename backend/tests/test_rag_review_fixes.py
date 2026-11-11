"""성우 11/9 RAG 리뷰 17지점 중 "맞음"으로 확인돼 고친 것들 (11-10).

3 잘린 LLM 응답 · 4 인수인계 조치는 조치 시각 기준 · 5 다른 결함 글은 추천·주의사항에 안 씀 ·
6 임베딩 없는 글도 코드로 찾음, 인코딩 실패는 500 이 아님 · 7·11 번역 · 8 작성자·공정 · 9 기간 검증 ·
10 과거 조치는 판정당 1건 · 13 성공률은 판정 단위 · 15 draft_source · 16 재확정 409.
"""

from __future__ import annotations

import datetime as dt

import httpx
import pytest
from conftest import login_as
from sqlalchemy import select, update

from app.db.models import ActionRecord, Inspection, InspectionDefect
from app.db.session import SessionLocal
from app.services import embeddings, llm

TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()


def _inspection(people, client, codes: list[str]) -> int:
    """판정 생성은 시연 환경의 관리자만 (11-10) — `client` 는 조치를 남길 사람일 뿐이다."""
    r = login_as(people, "manager").post(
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


def _action(client, iid: int, content: str, result: str | None = None) -> int:
    body = {"content": content}
    if result:
        body["result_status"] = result
    r = client.post(f"/api/inspections/{iid}/actions", json=body)
    assert r.status_code == 201, r.text
    return r.json()["action_id"]


def _keep(people, r) -> dict:
    assert r.status_code == 201, r.text
    people["reports"].append(r.json()["report_id"])
    return r.json()


def _knowhow(client, title, content, codes, caution=None, translations=None) -> int:
    r = client.post(
        "/api/knowhow",
        json={
            "title": title,
            "content": content,
            "defect_codes": codes,
            "conditions": {"caution": caution} if caution else None,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["knowhow_id"]


# ── 3. 잘린 응답은 초안으로 쓰지 않는다 ──────────────────────────────────────


def test_truncated_openai_response_is_dropped(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)

    def fake_post(*a, **k):
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "length", "message": {"content": "앞부분만"}}]},
            request=httpx.Request("POST", llm.OPENAI_CHAT_URL),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    assert llm.complete("아무 글") is None, "finish_reason=length 면 None → 구역 전문으로"
    assert llm.DEFAULT_MAX_TOKENS >= 4000


# ── 4·8·13. 인수인계 조치: 조치 시각 기준, 작성자·공정, 판정 단위 성공률 ─────


def test_handover_actions_follow_performed_at_and_carry_performer_and_place(people):
    w = login_as(people, "worker")
    old = _inspection(people, w, ["C01"])  # 어제 판정, 오늘 조치 2건(결과 없음 → 정상)
    a1 = _action(w, old, "[판정:결함] 1차 청소")
    a2 = _action(w, old, "[판정:결함] 2차 청소 후 재용접", "NORMAL")
    past = _inspection(people, w, ["C01"])  # 어제 판정, 어제 조치 → 기간 밖
    a3 = _action(w, past, "[판정:결함] 어제 한 조치", "NORMAL")
    yesterday = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)
    with SessionLocal() as s:
        s.execute(
            update(Inspection)
            .where(Inspection.inspection_id.in_([old, past]))
            .values(inspected_at=yesterday)
        )
        s.execute(
            update(ActionRecord).where(ActionRecord.action_id == a3).values(performed_at=yesterday)
        )
        s.commit()

    out = _keep(
        people,
        login_as(people, "manager").post(
            "/api/reports/handover",
            json={
                "period_from": TODAY.isoformat(),
                "period_to": TODAY.isoformat(),
                "process_id": people["p_mine"],
            },
        ),
    )
    text = {s["title"]: s["text"] for s in out["sections"]}

    assert f"W-{old}" in text["04 조치 기록"], "기간 전 판정이라도 오늘 한 조치는 들어간다"
    assert f"W-{past}" not in text["04 조치 기록"], "어제 한 조치는 오늘 인수인계에 없다"
    assert "담당" in text["04 조치 기록"] and "RH" in text["04 조치 기록"], "작성자·공정"
    assert "기공: 1/1건 (100%)" in text["05 효과 있었던 조치"], "조치 2건이지만 판정 1건 단위"
    assert "2차 청소 후 재용접" in text["05 효과 있었던 조치"]
    assert a1 and a2


# ── 5·7. 추천은 같은 결함 글만, 보는 사람 언어로 ─────────────────────────────


def test_recommendation_requires_matching_defect_code_and_uses_translation(people):
    m = login_as(people, "manager")
    other = _knowhow(m, "크랙 끝단", "끝단 되돌리기 용접", ["C09"])
    w = login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])

    out = w.get(f"/api/inspections/{iid}/similar").json()

    assert any(k["knowhow_id"] == other for k in out["knowhow"]), "화면 목록은 다른 코드로 채운다"
    assert out["recommendation"] is None, "다른 결함의 글은 추천하지 않는다"

    kid = _knowhow(m, "기공 노즐", "노즐 청소 뒤 재용접", ["C01"])
    with SessionLocal() as s:
        from app.db.models import Knowhow

        k = s.get(Knowhow, kid)
        k.translations = {"en": {"content": "Clean nozzle then reweld"}}
        s.commit()
    with SessionLocal() as s:
        from app.db.models import AppUser

        u = s.get(AppUser, people["ids"]["worker"])
        u.language, u.allowed_languages = "en", ["ko", "en"]
        s.commit()
    out = login_as(people, "worker").get(f"/api/inspections/{iid}/similar").json()
    assert out["recommendation"] == "Clean nozzle then reweld"


# ── 6. 임베딩 없는 글도 코드로 찾고, 인코딩 실패는 500 이 아니다 ─────────────


def test_knowhow_without_embedding_is_still_found_by_code(people):
    m = login_as(people, "manager")
    kid = _knowhow(m, "기공 지그", "지그 재고정", ["C01"])
    with SessionLocal() as s:
        from app.db.models import Knowhow

        s.get(Knowhow, kid).embedding = None
        s.commit()
    w = login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])

    out = w.get(f"/api/inspections/{iid}/similar").json()

    hit = next(k for k in out["knowhow"] if k["knowhow_id"] == kid)
    assert hit["similarity"] is None


def test_encode_failure_does_not_break_knowhow_create(people):
    class Broken:
        def encode(self, *a, **k):
            raise RuntimeError("boom")

    assert embeddings._encode_with(Broken(), "기공") is None, "예외를 삼키고 None"
    r = login_as(people, "manager").post(
        "/api/knowhow", json={"content": "인코딩 실패해도 저장", "defect_codes": ["C01"]}
    )
    assert r.status_code == 201, r.text


# ── 9·15·16. 기간 검증, draft_source, 재확정 409 ──────────────────────────────


def test_period_validation_and_draft_source_and_double_confirm(people):
    m = login_as(people, "manager")
    bad = {"period_from": "2026-11-10", "period_to": "2026-11-01"}
    assert m.post("/api/reports/quality", json=bad).status_code == 422
    assert m.post("/api/reports/handover", json=bad).status_code == 422
    long = {"period_from": "2024-01-01", "period_to": "2026-11-01"}
    assert m.post("/api/reports/performance", json=long).status_code == 422

    out = _keep(people, m.post("/api/reports/handover", json={"period_to": TODAY.isoformat()}))
    assert out["period_from"] == (TODAY - dt.timedelta(days=1)).isoformat(), (
        "한쪽만 주면 그 기준 하루"
    )
    assert out["params"]["draft_source"] == "sections"  # conftest 가 LLM 을 None 으로 둔다

    q = _keep(people, m.post("/api/reports/quality", json={}))
    assert q["params"]["draft_source"] == "sections"
    rid = q["report_id"]
    assert m.patch(f"/api/reports/{rid}/confirm", json={"final_content": "확정"}).status_code == 200
    assert (
        m.patch(f"/api/reports/{rid}/confirm", json={"final_content": "덮어쓰기"}).status_code
        == 409
    )
    assert m.get(f"/api/reports/{rid}").json()["final_content"] == "확정"


# ── 10. 과거 조치는 판정당 마지막 1건 ─────────────────────────────────────────


def test_past_actions_one_per_inspection(people):
    w = login_as(people, "worker")
    busy = _inspection(people, w, ["C01"])
    for i in range(4):
        _action(w, busy, f"[판정:결함] 조치 {i}")
    now = _inspection(people, w, ["C01"])

    acts = w.get(f"/api/inspections/{now}/similar").json()["actions"]

    assert [a["inspection_id"] for a in acts].count(busy) == 1
    assert next(a for a in acts if a["inspection_id"] == busy)["content"].endswith("조치 3")


@pytest.mark.parametrize("field", ["caution", "content"])
def test_handover_caution_uses_viewer_language(people, field):
    m = login_as(people, "manager")
    kid = _knowhow(
        m, "기공 주의", "원문 본문", ["C01"], caution="원문 주의" if field == "caution" else None
    )
    with SessionLocal() as s:
        from app.db.models import Knowhow

        s.get(Knowhow, kid).translations = {"en": {field: "translated text"}}
        s.commit()
    w = login_as(people, "worker")
    _inspection(people, w, ["C01"])
    with SessionLocal() as s:
        from app.db.models import AppUser

        s.get(AppUser, people["ids"]["manager"]).language = "en"
        s.commit()

    out = _keep(people, login_as(people, "manager").post("/api/reports/handover"))
    text = {s["title"]: s["text"] for s in out["sections"]}
    assert "translated text" in text["06 주의사항"]
    assert select  # noqa: B018 — import 유지
