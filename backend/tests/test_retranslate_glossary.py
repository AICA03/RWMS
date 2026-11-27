"""옛 용어집으로 만든 번역 다시 만들기 (11-23, scripts/retranslate_glossary.py)."""

from __future__ import annotations

from scripts.retranslate_glossary import (
    refresh_knowhow,
    refresh_notice,
    stale_knowhow,
    stale_notices,
)

from app.db.models import Knowhow, Notice
from app.db.session import SessionLocal
from app.services import translate

OLD = {"en": {"content": "old en"}, "id": {"content": "Yongrak"}, "th": {"content": "ยงรัก"}}


def _knowhow(people, content: str, language: str = "ko") -> int:
    with SessionLocal() as s:
        k = Knowhow(
            author_id=people["ids"]["manager"],
            content=content,
            source_language=language,
            translations=OLD,
        )
        s.add(k)
        s.commit()
        return k.knowhow_id


def test_only_korean_text_with_the_terms_is_picked(people):
    hit = _knowhow(people, "용락은 틈새 때문 — 지그 체결 확인")
    other_term = _knowhow(people, "기공은 가스 유량 확인")
    other_language = _knowhow(people, "용락 burn-through", language="en")
    with SessionLocal() as s:
        s.add(
            Notice(
                content="과볼록 주의",
                source_language="ko",
                translations={"id": "old"},
                created_by=people["ids"]["manager"],
            )
        )
        s.commit()
        picked = {k.knowhow_id for k in stale_knowhow(s)}
        notices = [n.content for n in stale_notices(s)]

    assert hit in picked
    assert other_term not in picked
    assert other_language not in picked
    assert "과볼록 주의" in notices


def test_refresh_replaces_stored_translations(people):
    kid = _knowhow(people, "용락 주의")
    with SessionLocal() as s:
        k = s.get(Knowhow, kid)
        refresh_knowhow(k)
        s.commit()
        s.refresh(k)
        assert k.translations["id"]["content"] == "id:용락 주의"
        assert k.translations["th"]["content"] == "th:용락 주의"


def test_failed_translation_keeps_the_old_one(people, monkeypatch):
    def down(text, source, target, kind="memo"):
        raise translate.TranslateError("번역 서버 죽음")

    monkeypatch.setattr(translate, "translate", down)
    kid = _knowhow(people, "용락 주의")
    with SessionLocal() as s:
        k = s.get(Knowhow, kid)
        refresh_knowhow(k)
        n = Notice(
            content="용락 주의",
            source_language="ko",
            translations={"id": "old id", "th": "old th"},
            created_by=people["ids"]["manager"],
        )
        refresh_notice(n)

        assert k.translations == OLD
        assert n.translations["id"] == "old id"
