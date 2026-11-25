"""11-25 웹 QA·백엔드 점검 — 담당 1 보고서·번역 (성우 점검 글 1-1 ~ 1-6).

1-7(다시 연 보고서의 그래프 숫자)은 `params.snapshot` 으로 이미 고쳤다 — test_report_snapshot.py.
"""

from __future__ import annotations

from conftest import login_as
from test_rag_review_fixes import _action, _inspection, _keep, _knowhow
from test_reports import TODAY

from app.services.similar_cases import DEFECT_KO

BODY = {"title": "기공 노즐", "content": "노즐 청소 뒤 재용접", "defect_codes": ["C01"]}


def _section(report: dict, title: str) -> dict:
    return next(s for s in report["sections"] if s["title"] == title)


def test_representative_cases_appear_in_the_draft(people, monkeypatch):
    """1-1. 고른 「대표 불량 사례」가 params 에만 남고 초안 어디에도 없었다."""
    from app.services import llm

    m, w = login_as(people, "manager"), login_as(people, "worker")
    inside = _inspection(people, w, ["C01"])
    # 선택창의 기간·공정은 보고서 조건과 따로라 보고서 범위 밖의 판정도 고를 수 있다
    r = m.post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_other"]}
    )
    assert r.status_code == 201, r.text
    outside = r.json()["inspection_id"]
    people["inspections"].append(outside)
    # LLM 이 구역 전문을 그대로 돌려준다 — 근거 검증을 통과해야 하는 글이다
    monkeypatch.setattr(
        llm, "complete", lambda prompt, **_: prompt.split("<자료>\n")[1].split("\n</자료>")[0]
    )
    body = {"period_from": TODAY, "period_to": TODAY, "process_id": people["p_mine"]}
    picked = {**body, "inspection_ids": [inside, outside]}

    for path, title in (
        ("quality", "02 주요 결함 및 공정 현황"),
        ("performance", "03 당기 문제점·대응 계획"),
    ):
        out = _keep(people, m.post(f"/api/reports/{path}", json=picked))
        sec = _section(out, title)
        assert f"대표 불량 사례: W-{inside} (" in sec["text"], sec["text"]
        assert f"W-{outside} (" in sec["text"] and DEFECT_KO["C01"] in sec["text"]
        assert {inside, outside} <= set(sec["evidence"])
        assert f"W-{outside}" in out["draft_content"]
        assert out["params"]["draft_source"] == "llm", (
            "범위 밖 사례 때문에 LLM 글이 버려지면 안 된다"
        )
        assert any(c.get("inspection_id") == outside for c in out["citations"])
        assert out["params"]["inspection_ids"] == [inside, outside]
        assert outside not in {x["inspection_id"] for x in out["params"]["snapshot"]["rows"]}, (
            "집계는 보고서 기간·공정 그대로"
        )

    plain = _keep(people, m.post("/api/reports/quality", json=body))
    assert "대표 불량 사례" not in plain["draft_content"]


def test_section_03_shows_knowhow_title_in_the_writers_language(people):
    """1-2. 인도네시아어 작업자가 쓴 현장 지식 제목이 03 에서만 원문 그대로였다 (05 는 번역본)."""
    m, w = login_as(people, "manager"), login_as(people, "worker")
    r = m.patch(
        f"/api/users/{people['ids']['worker']}",
        json={"allowed_languages": ["ko", "id"], "language": "id"},
    )
    assert r.status_code == 200, r.text
    _knowhow(login_as(people, "worker"), "Judul asli", "Isi asli", ["C01"])
    iid = _inspection(people, w, ["C01"])
    _action(w, iid, "[판정:결함] 재용접")

    ncr = _keep(people, m.post("/api/reports/nonconformance", json={"inspection_ids": [iid]}))
    assert "ko:Judul asli" in _section(ncr, "05 재발방지 대책")["text"]
    assert "관련 현장 지식: ko:Judul asli" in _section(ncr, "03 원인 분석")["text"]

    perf = _keep(
        people,
        m.post(
            "/api/reports/performance",
            json={"period_from": TODAY, "period_to": TODAY, "process_id": people["p_mine"]},
        ),
    )
    assert "「ko:Judul asli」" in _section(perf, "03 당기 문제점·대응 계획")["text"]


def test_notice_does_not_name_defects_of_a_confirmed_normal(people):
    """1-3. 정상으로 고친 건이 통보서에 「W-177: 정상 · 기공」으로 나왔다."""
    m, w = login_as(people, "manager"), login_as(people, "worker")
    fixed = _inspection(people, w, ["C01"])
    _action(w, fixed, "[판정:정상] 확인함")
    bad = _inspection(people, w, ["C01"])
    _action(w, bad, "[판정:결함] 재용접")

    out = _keep(people, m.post("/api/reports/notice", json={"inspection_ids": [fixed, bad]}))
    lines = _section(out, "03 불량 내용·대상 목록")["text"].split("\n")
    assert f"W-{fixed}: 정상 · -" in lines
    assert f"W-{bad}: 결함 · {DEFECT_KO['C01']}" in lines


def test_notice_is_translated_from_korean_whatever_the_managers_language(people):
    """1-4. 관리자 화면 언어가 id 면 id 번역이 안 만들어져 인도네시아어 작업자가 한국어 원문만 봤다."""
    m = login_as(people, "manager")
    r = m.post(
        "/api/notices",
        json={"content": "3시에 안전 점검", "ends_at": None},
        headers={"X-UI-Language": "id"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["translations"] == {
        lang: f"{lang}:3시에 안전 점검" for lang in ("en", "id", "th")
    }


def test_failed_translation_on_edit_keeps_what_was_translated(people, monkeypatch):
    """1-5. 수정 때 번역이 실패하면(OpenAI 장애) 있던 번역이 통째로 지워졌다."""
    from app.services import translate

    w = login_as(people, "worker")
    k = w.post("/api/knowhow", json={**BODY, "conditions": {"caution": "속도 확인"}}).json()
    assert k["translations"]["en"]["content"] == "en:" + BODY["content"]

    def down(text, source, target, kind="memo"):
        raise translate.TranslateError("down")

    monkeypatch.setattr(translate, "translate", down)
    r = w.patch(f"/api/knowhow/{k['knowhow_id']}", json={**BODY, "title": "고친 제목"})
    assert r.status_code == 200, r.text
    for lang in ("en", "id", "th"):
        # 그대로인 칸은 번역을 지키고, 바뀐 칸·지운 칸의 옛 번역은 남기지 않는다(원문이 보인다)
        assert r.json()["translations"][lang] == {"content": f"{lang}:" + BODY["content"]}

    # 키가 없을 때(None)도 같다
    monkeypatch.setattr(translate, "translate", lambda text, source, target, kind="memo": None)
    again = w.patch(f"/api/knowhow/{k['knowhow_id']}", json={**BODY, "title": "또 고침"}).json()
    assert again["translations"]["th"] == {"content": "th:" + BODY["content"]}


def test_performance_04_counts_works_not_action_records(people):
    """1-6. 「조치 기록 N건」은 실제로는 조치가 있는 작업 수다."""
    m, w = login_as(people, "manager"), login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])
    _action(w, iid, "[판정:결함] 재용접")
    _action(w, iid, "[판정:정상] 재검사 통과")
    out = _keep(
        people,
        m.post(
            "/api/reports/performance",
            json={"period_from": TODAY, "period_to": TODAY, "process_id": people["p_mine"]},
        ),
    )
    text = _section(out, "04 전기 대응 실적")["text"]
    assert "조치 기록이 있는 작업은 " in text and "조치 기록은" not in text
