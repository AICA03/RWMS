"""메모 다국어 (11-16 팀 회의) — 조치 content 는 영어로 저장, 보는 사람 언어로 볼 때 번역.

OpenAI 는 부르지 않는다. conftest 의 `_fake_translate` 가 `대상언어:원문` 을 돌려준다.
"""

from __future__ import annotations

import pytest
from conftest import login_as
from sqlalchemy import select, update

from app.db.models import ActionRecord, ActionRecordTranslation, AppUser
from app.db.session import SessionLocal
from app.services import memo_translation, translate


def _set_language(people, who: str, language: str) -> None:
    with SessionLocal() as s:
        s.execute(
            update(AppUser).where(AppUser.user_id == people["ids"][who]).values(language=language)
        )
        s.commit()


def _make_inspection(people) -> int:
    r = login_as(people, "manager").post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    people["inspections"].append(r.json()["inspection_id"])
    return r.json()["inspection_id"]


def _stored(action_id: int) -> ActionRecord:
    with SessionLocal() as s:
        return s.get(ActionRecord, action_id)


# ── 표시는 번역하지 않는다 (DB 없이) ─────────────────────────────


def test_markers_are_kept_and_only_text_is_translated():
    out = memo_translation.translate_content("[판정:결함] รูไม่ใหญ่\n[변경 사유] ขุดลึก", "th", "ko")

    assert out == "[판정:결함] ko:รูไม่ใหญ่\n[변경 사유] ko:ขุดลึก"


def test_empty_memo_placeholder_is_not_translated(monkeypatch):
    calls = []
    monkeypatch.setattr(translate, "translate", lambda *a: calls.append(a) or "x")

    out = memo_translation.translate_content("[판정:정상] (메모 없음)", "th", "en")

    assert out == "[판정:정상] (메모 없음)"
    assert calls == []


def test_same_language_is_not_translated(monkeypatch):
    monkeypatch.setattr(translate, "translate", lambda *a: pytest.fail("부르면 안 된다"))

    assert memo_translation.translate_content("[판정:결함] porosity", "en", "en") == (
        "[판정:결함] porosity"
    )


def test_no_key_raises(monkeypatch):
    monkeypatch.setattr(translate, "translate", lambda *a: None)

    with pytest.raises(memo_translation.TranslationUnavailable):
        memo_translation.translate_content("[판정:결함] รู", "th", "en")


# ── 번역 지시문 (11-16) ─────────────────────────────────────────


def test_instruction_has_domain_kind_and_glossary():
    text = translate._instruction("en", "th", "notice")

    assert translate.DOMAIN in text
    assert translate.KINDS["notice"] in text
    assert "grind = เจียร" in text
    assert "burn-through = เชื่อมทะลุ" in text  # 11-19 화면 사전과 같은 말로 채웠다


def test_glossary_skips_terms_without_a_word_in_the_target_language(monkeypatch):
    monkeypatch.setattr(translate, "GLOSSARY", (("용락", "burn-through", "", ""),))

    assert translate._glossary_lines("en", "th") == []


def test_glossary_pairs_the_two_languages():
    text = translate._instruction("id", "th", "memo")

    assert "porositas = รูพรุน" in text
    assert translate._glossary_lines("ko", "en")[0] == "정상 = normal"


# ── 계정 언어 ─────────────────────────────────────────────────────


def test_login_returns_account_language(people):
    _set_language(people, "worker", "th")
    w = login_as(people, "worker")

    assert w.get("/api/auth/me").json()["language"] == "th"


def test_new_account_language_defaults_to_korean(people):
    m = login_as(people, "manager")

    assert m.get("/api/auth/me").json()["language"] == "ko"


# ── 저장은 영어로, 보는 사람 언어로 볼 때 번역 (11-16) ────────────


def test_action_is_stored_in_english_and_translated_for_viewers(people, monkeypatch):
    _set_language(people, "worker", "th")
    w = login_as(people, "worker")
    iid = _make_inspection(people)

    calls = []
    real = translate.translate
    monkeypatch.setattr(translate, "translate", lambda *a: calls.append(a) or real(*a))
    r = w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] รูไม่ใหญ่"})

    assert r.status_code == 201, r.text
    action_id = r.json()["action_id"]
    stored = _stored(action_id)
    assert stored.content == "[판정:결함] en:รูไม่ใหญ่"  # DB 에는 영어
    assert stored.source_language == "th" and stored.content_language == "en"
    # 작업자 본인에게는 영어를 다시 계정 언어로
    assert r.json()["content"] == "[판정:결함] th:en:รูไม่ใหญ่"
    assert r.json()["content_language"] == "th"

    # 한국어 관리자는 영어 → 한국어
    m = login_as(people, "manager")
    shown = m.get(f"/api/inspections/{iid}").json()["actions"][0]
    assert shown["content"] == "[판정:결함] ko:en:รูไม่ใหญ่"
    assert shown["content_language"] == "ko"
    assert shown["source_language"] == "th"
    assert [(c[1], c[2]) for c in calls] == [("th", "en"), ("en", "th"), ("en", "ko")]


def test_english_viewer_sees_stored_english(people, monkeypatch):
    _set_language(people, "manager", "en")
    w = login_as(people, "worker")
    iid = _make_inspection(people)
    w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] 재용접"})

    monkeypatch.setattr(translate, "translate", lambda *a: pytest.fail("영어는 번역하지 않는다"))
    shown = login_as(people, "manager").get(f"/api/inspections/{iid}").json()["actions"][0]

    assert shown["content"] == "[판정:결함] en:재용접"
    assert shown["content_language"] == "en"


def test_translations_are_made_once_and_reused(people, monkeypatch):
    _set_language(people, "manager", "id")
    w = login_as(people, "worker")
    iid = _make_inspection(people)
    action_id = w.post(
        f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] 재용접"}
    ).json()["action_id"]

    def languages():
        with SessionLocal() as s:
            return set(
                s.scalars(
                    select(ActionRecordTranslation.language).where(
                        ActionRecordTranslation.action_id == action_id
                    )
                )
            )

    # 저장 응답이 작업자 언어(ko)로 보여 주며 만든 것뿐 — 다른 언어는 미리 만들지 않는다
    assert languages() == {"ko"}
    m = login_as(people, "manager")
    assert m.get(f"/api/inspections/{iid}").status_code == 200
    assert languages() == {"ko", "id"}, "본 사람 언어만 만든다"

    monkeypatch.setattr(translate, "translate", lambda *a: pytest.fail("저장된 번역을 써야 한다"))
    assert m.get(f"/api/inspections/{iid}").status_code == 200
    assert m.get("/api/inspections", params={"process_id": people["p_mine"]}).status_code == 200


def test_list_shows_actions_in_viewer_language(people):
    _set_language(people, "manager", "id")
    w = login_as(people, "worker")
    iid = _make_inspection(people)
    w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] 재용접"})

    rows = login_as(people, "manager").get("/api/inspections", params={"limit": 200}).json()
    row = next(x for x in rows if x["inspection_id"] == iid)

    assert row["actions"][0]["content"] == "[판정:결함] id:en:재용접"


def test_save_is_refused_without_key(people, monkeypatch):
    """영어로 못 바꾸면 저장하지 않는다 (11-16) — 키가 없으면 503."""
    monkeypatch.setattr(translate, "translate", lambda *a, **k: None)
    w = login_as(people, "worker")
    iid = _make_inspection(people)

    r = w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] 재용접"})

    assert r.status_code == 503, r.text
    assert login_as(people, "manager").get(f"/api/inspections/{iid}").json()["actions"] == []


def test_memo_without_text_saves_without_key(people, monkeypatch):
    """표시만 있는 메모는 번역할 글이 없다 — 키가 없어도 저장된다."""
    monkeypatch.setattr(translate, "translate", lambda *a, **k: None)
    w = login_as(people, "worker")
    iid = _make_inspection(people)

    r = w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:정상] (메모 없음)"})

    assert r.status_code == 201, r.text
    assert _stored(r.json()["action_id"]).content == "[판정:정상] (메모 없음)"


def test_save_is_refused_when_translation_fails(people, monkeypatch):
    """OpenAI 오류면 502 — 저장하지 않는다."""

    def broken(*a, **k):
        raise translate.TranslateError("x")

    monkeypatch.setattr(translate, "translate", broken)
    w = login_as(people, "worker")
    iid = _make_inspection(people)

    r = w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] 재용접"})

    assert r.status_code == 502, r.text
    assert login_as(people, "manager").get(f"/api/inspections/{iid}").json()["actions"] == []


def test_view_falls_back_to_stored_english_when_translation_fails(people, monkeypatch):
    _set_language(people, "manager", "th")
    w = login_as(people, "worker")
    iid = _make_inspection(people)
    w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] 재용접"})

    def broken(*a):
        raise translate.TranslateError("x")

    monkeypatch.setattr(translate, "translate", broken)
    shown = login_as(people, "manager").get(f"/api/inspections/{iid}").json()["actions"][0]

    assert shown["content"] == "[판정:결함] en:재용접"
    assert shown["content_language"] == "en"


def test_record_before_multilingual_is_shown_as_is(people):
    w = login_as(people, "worker")
    iid = _make_inspection(people)
    with SessionLocal() as s:  # 시연 데이터처럼 언어 없이 한국어로 들어간 기록
        s.add(
            ActionRecord(
                inspection_id=iid,
                content="[판정:결함] 가스 유량 조정",
                performed_by=people["ids"]["worker"],
            )
        )
        s.commit()

    shown = w.get(f"/api/inspections/{iid}").json()["actions"][0]

    assert shown["content"] == "[판정:결함] 가스 유량 조정"
    assert shown["content_language"] is None


def test_record_in_other_language_is_translated_from_that_language(people):
    """11-16 전에 쓴 언어 그대로 저장된 기록 — content_language 에서 바로 번역한다."""
    w = login_as(people, "worker")
    iid = _make_inspection(people)
    with SessionLocal() as s:
        s.add(
            ActionRecord(
                inspection_id=iid,
                content="[판정:결함] รูไม่ใหญ่",
                source_language="th",
                content_language="th",
                performed_by=people["ids"]["worker"],
            )
        )
        s.commit()

    shown = w.get(f"/api/inspections/{iid}").json()["actions"][0]  # 작업자 계정 언어 ko

    assert shown["content"] == "[판정:결함] ko:รูไม่ใหญ่"
    assert shown["content_language"] == "ko"


# ── 근무자 관리: 계정 언어 ─────────────────────────────────────────


def test_manager_sets_language_on_update(people):
    m = login_as(people, "manager")

    r = m.patch(
        f"/api/users/{people['ids']['worker']}",
        # 10-28 부터 language 는 allowed_languages 안에 있어야 한다 (API_REQUESTS.md 10절)
        json={
            "process_ids": [people["p_mine"]],
            "language": "th",
            "allowed_languages": ["ko", "th"],
        },
    )

    assert r.status_code == 200, r.text
    assert r.json()["language"] == "th"


def test_unknown_language_is_rejected(people):
    m = login_as(people, "manager")

    r = m.patch(
        f"/api/users/{people['ids']['worker']}",
        json={"process_ids": [people["p_mine"]], "language": "xx"},
    )

    assert r.status_code == 422


# ── 인수인계 초안: 메모는 만드는 관리자 계정 언어로 넣는다 ──────────


def test_handover_draft_uses_memo_in_managers_language(people, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)  # LLM 없이 목록만 나오는 초안
    _set_language(people, "worker", "th")
    w = login_as(people, "worker")
    iid = _make_inspection(people)  # 더미 모델이 HOLD → 열린 TASK 가 생긴다
    w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] รูไม่ใหญ่"})

    r = login_as(people, "manager").post("/api/reports/handover")

    assert r.status_code == 201, r.text
    people["reports"].append(r.json()["report_id"])
    # 11-03 부터 인수인계 구역은 `[판정:…]` 표시를 떼고 글만 싣는다 — 번역(관리자 언어)은 그대로
    assert "ko:en:รูไม่ใหญ่" in r.json()["draft_content"]


def test_report_sections_show_memo_in_managers_language(people, monkeypatch):
    import json

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    _set_language(people, "worker", "th")
    w = login_as(people, "worker")
    iid = _make_inspection(people)
    w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] รูไม่ใหญ่"})

    r = login_as(people, "manager").post(
        "/api/reports/nonconformance", json={"inspection_ids": [iid]}
    )

    assert r.status_code == 201, r.text
    people["reports"].append(r.json()["report_id"])
    text = json.dumps(r.json(), ensure_ascii=False)
    assert "[판정:결함] ko:en:รูไม่ใหญ่" in text
