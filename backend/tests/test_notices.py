"""전체 공지 (10-28 · API_REQUESTS.md 8절) — 관리자만 쓰고, 게시 중은 하나, 번역은 저장 때."""

from __future__ import annotations

import datetime as dt

from conftest import login_as as _client


def test_notice_lifecycle_and_translations(people):
    m = _client(people, "manager")
    w = _client(people, "worker")

    assert w.post("/api/notices", json={"content": "x", "ends_at": None}).status_code == 403
    assert m.post("/api/notices", json={"content": "   ", "ends_at": None}).status_code == 422
    past = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).isoformat()
    assert m.post("/api/notices", json={"content": "x", "ends_at": past}).status_code == 422

    r = m.post("/api/notices", json={"content": "3시에 안전 점검", "ends_at": None})
    assert r.status_code == 201, r.text
    first = r.json()
    # 관리자 계정 언어 ko → 나머지 5개 언어. conftest 의 가짜 번역은 "대상언어:원문"
    assert set(first["translations"]) == {"en", "id", "th", "km", "si"}
    assert first["translations"]["th"] == "th:3시에 안전 점검"
    assert first["created_by"] == people["ids"]["manager"] and first["created_by_name"] == "관리자"
    assert first["closed_at"] is None

    cur = w.get("/api/notices/current")
    assert cur.status_code == 200 and cur.json()["notice_id"] == first["notice_id"]

    # 새로 올리면 게시 중이던 것은 내려간다
    later = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).isoformat()
    second = m.post("/api/notices", json={"content": "두 번째", "ends_at": later}).json()
    assert second["ends_at"] is not None
    listed = {n["notice_id"]: n for n in w.get("/api/notices").json()}
    assert listed[first["notice_id"]]["closed_at"] is not None
    assert listed[second["notice_id"]]["closed_at"] is None
    assert w.get("/api/notices/current").json()["notice_id"] == second["notice_id"]

    assert w.patch(f"/api/notices/{second['notice_id']}/close").status_code == 403
    assert m.patch(f"/api/notices/{second['notice_id']}/close").status_code == 200
    assert m.patch(f"/api/notices/{second['notice_id']}/close").status_code == 409
    assert m.patch(f"/api/notices/{first['notice_id']}/close").status_code == 409
    assert m.patch("/api/notices/999999/close").status_code == 404
    cur = w.get("/api/notices/current")
    assert cur.status_code == 204 or cur.json()["notice_id"] not in (
        first["notice_id"],
        second["notice_id"],
    )


def test_notice_without_translation_key_still_posts(people, monkeypatch):
    """OPENAI_API_KEY 가 없으면 translate() 가 None → 번역은 전부 빈 값, 공지는 올라간다."""
    from app.services import translate

    monkeypatch.setattr(translate, "translate", lambda text, source, target: None)
    r = _client(people, "manager").post(
        "/api/notices", json={"content": "키 없음", "ends_at": None}
    )
    assert r.status_code == 201, r.text
    assert r.json()["translations"] == {"en": "", "id": "", "th": "", "km": "", "si": ""}
