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
            f"/api/knowhow/{k['knowhow_id']}", json={**BODY, "defect_codes": ["C12"]}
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
    # role 은 현장 지식 작성자 고르기(본인+관리자)용 (11-04)
    assert rows[people["ids"]["manager"]]["role"] == "MANAGER"
    assert set(rows[people["ids"]["worker"]].keys()) == {"user_id", "login_id", "name", "role"}


# ── 10-29 · 현장 지식 번역 (API_REQUESTS.md 12절) ──
# conftest 의 가짜 번역은 "대상언어:원문" 을 돌려준다


def test_knowhow_translated_on_save(people):
    """저장 때 작성 언어(ko)를 뺀 5개 언어로 제목·본문·조건 글을 번역한다. 코드값·빈 칸은 안 한다."""
    body = {
        **BODY,
        "conditions": {**BODY["conditions"], "caution": "이동 속도도 확인.", "situation": "  "},
    }
    w = _client(people, "worker")
    r = w.post("/api/knowhow", json=body)
    assert r.status_code == 201, r.text
    k = r.json()
    assert k["source_lang"] == "ko"
    assert set(k["translations"]) == {"en", "id", "th", "km", "si"}
    assert k["translations"]["th"] == {
        "title": "th:" + BODY["title"],
        "content": "th:" + BODY["content"],
        "caution": "th:이동 속도도 확인.",
    }
    assert k["conditions"]["gas"] == "18 → 20 L/min"  # 원문 conditions 는 그대로

    # 수정하면 다시 번역한다 (조건 글을 지우면 번역에서도 빠진다)
    r = w.patch(f"/api/knowhow/{k['knowhow_id']}", json={**BODY, "title": "고친 제목"})
    assert r.status_code == 200, r.text
    assert r.json()["translations"]["en"] == {
        "title": "en:고친 제목",
        "content": "en:" + BODY["content"],
    }
    listed = next(
        x
        for x in _client(people, "other").get("/api/knowhow").json()
        if x["knowhow_id"] == k["knowhow_id"]
    )
    assert listed["source_lang"] == "ko"
    assert listed["translations"]["si"]["title"] == "si:고친 제목"


def test_knowhow_source_lang_follows_author_language(people):
    """작성자 계정 언어가 id 면 source_lang 도 id, 번역은 id 를 뺀 5개. 관리자가 고쳐도 그대로."""
    m = _client(people, "manager")
    r = m.patch(
        f"/api/users/{people['ids']['worker']}",
        json={"allowed_languages": ["ko", "id"], "language": "id"},
    )
    assert r.status_code == 200, r.text
    k = _create(people)
    assert k["source_lang"] == "id"
    assert set(k["translations"]) == {"ko", "en", "th", "km", "si"}
    assert k["translations"]["ko"]["title"] == "ko:" + BODY["title"]

    edited = m.patch(
        f"/api/knowhow/{k['knowhow_id']}", json={**BODY, "title": "관리자 수정"}
    ).json()
    assert edited["source_lang"] == "id"
    assert edited["translations"]["ko"]["title"] == "ko:관리자 수정"


def test_knowhow_without_translation_key_still_saves(people, monkeypatch):
    """OPENAI_API_KEY 가 없으면 translate() 가 None → 칸이 비고, 글은 저장된다."""
    from app.services import translate

    monkeypatch.setattr(translate, "translate", lambda text, source, target: None)
    k = _create(people)
    assert k["translations"] == {"en": {}, "id": {}, "th": {}, "km": {}, "si": {}}
