"""옛 용어집으로 만든 번역 다시 만들기 (11-23).

11-19 전에는 서버 용어집(services/translate.py GLOSSARY)의 용락·과볼록 인도네시아어·태국어 칸이 비어 있어,
그때 저장한 현장 지식·공지 번역에 「Yongrak」 같은 음역이 남아 있다. 저장된 번역은 그 글을 다시 저장하기
전에는 바뀌지 않으므로, 원문에 그 낱말이 든 한국어 글만 골라 번역을 다시 만든다.

    python scripts/retranslate_glossary.py            # 대상만 센다 (아무것도 바꾸지 않는다)
    python scripts/retranslate_glossary.py --apply    # 다시 번역해 저장한다 (OpenAI 호출)

번역에 실패한 칸·언어는 옛 번역을 그대로 둔다. 조치 메모 번역(action_record_translation)은 건드리지 않는다.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api import knowhow as knowhow_api  # noqa: E402
from app.api import notices as notices_api  # noqa: E402
from app.db.models import Knowhow, Notice  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402

# 11-19 에 용어집 인도네시아어·태국어 칸을 채운 낱말 (한국어 원문 기준)
TERMS = ("용락", "과볼록")


def _has_term(texts) -> bool:
    return any(term in text for text in texts for term in TERMS)


def stale_knowhow(s: Session) -> list[Knowhow]:
    rows = s.scalars(
        select(Knowhow).where(Knowhow.source_language == "ko").order_by(Knowhow.knowhow_id)
    )
    return [k for k in rows if _has_term(knowhow_api._texts(k).values())]


def stale_notices(s: Session) -> list[Notice]:
    rows = s.scalars(
        select(Notice).where(Notice.source_language == "ko").order_by(Notice.notice_id)
    )
    return [n for n in rows if _has_term([n.content])]


def refresh_knowhow(k: Knowhow) -> None:
    """저장 때와 같은 번역(api/knowhow.py)을 다시 부른다. 실패한 칸은 옛 번역을 둔다."""
    old = k.translations or {}
    new = knowhow_api._translations(k, k.source_language)
    k.translations = {lang: {**old.get(lang, {}), **fields} for lang, fields in new.items()}


def refresh_notice(n: Notice) -> None:
    old = n.translations or {}
    new = notices_api._translations(n.content, n.source_language)
    n.translations = {lang: text or old.get(lang, "") for lang, text in new.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="다시 번역해 저장한다 (OpenAI 호출)")
    args = parser.parse_args()
    with SessionLocal() as s:
        ks, ns = stale_knowhow(s), stale_notices(s)
        print(f"대상: 현장 지식 {len(ks)}건 · 공지 {len(ns)}건 (원문에 {' · '.join(TERMS)})")
        if not args.apply:
            print("바꾸지 않았다 — 저장하려면 --apply")
            return
        if not os.getenv("OPENAI_API_KEY"):
            sys.exit("OPENAI_API_KEY 가 없다 — 아무것도 바꾸지 않음")
        for k in ks:
            refresh_knowhow(k)
        for n in ns:
            refresh_notice(n)
        s.commit()
        print("다시 번역해 저장했다")


if __name__ == "__main__":
    main()
