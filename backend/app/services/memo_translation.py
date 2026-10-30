"""조치 기록(메모)의 다국어 처리 (10-26) — 저장은 영어로, 보여 줄 때는 보는 사람 계정 언어로.

흐름
  저장: 작업자가 쓴 content(계정 언어) → 영어로 번역해 action_record.content 에 저장.
        번역이 실패하면 저장하지 않는다(DB 에는 영어만 — 10-26 결정). 다른 지원 언어 번역은
        이때 미리 만들어 둔다(실패해도 저장은 그대로, 볼 때 다시 시도).
  조회: action_record_translation 에 그 언어 번역이 있으면 그대로, 없으면 번역해 저장한 뒤 돌려준다.
        조회 때 번역이 실패하면 영어를 그대로 보여 준다(화면이 깨지지 않게).

화면이 content 앞에 붙이는 표시(`[판정:결함]`, `[변경 사유]`, `(메모 없음)`)는 번역하지 않는다 —
프론트가 이 표시로 판정을 읽어 낸다(frontend/src/pages/result-model.ts parseContent).
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import ActionRecord, ActionRecordTranslation
from app.services import translate
from app.services.languages import STORAGE_LANGUAGE, SUPPORTED_LANGUAGES

# 번역하지 않고 그대로 두는 표시. 대괄호 표시 전부 + 빈 메모 자리표시.
MARKER = re.compile(r"(\[[^\]\n]*\]|\(메모 없음\))")

# 목록 화면에서 번역이 한꺼번에 필요할 때 동시에 보내는 수.
MAX_PARALLEL = 8


class TranslationUnavailable(Exception):
    """OPENAI_API_KEY 가 없다. 라우터가 503 으로 바꾼다."""


def translate_content(content: str, source: str, target: str) -> str:
    """표시는 그대로 두고 그 사이 글만 번역한다. 실패하면 TranslateError·TranslationUnavailable."""
    if source == target:
        return content
    parts = []
    for piece in MARKER.split(content):
        if MARKER.fullmatch(piece) or not any(ch.isalpha() for ch in piece):
            parts.append(piece)  # 표시·공백·숫자만 있는 조각은 그대로
            continue
        stripped = piece.strip()
        result = translate.translate(stripped, source, target)
        if result is None:
            raise TranslationUnavailable
        # 앞뒤 공백·줄바꿈은 원래대로 — 표시와 글 사이 간격이 화면 파싱에 쓰인다
        lead = piece[: len(piece) - len(piece.lstrip())]
        trail = piece[len(piece.rstrip()) :]
        parts.append(lead + result + trail)
    return "".join(parts)


def to_storage(content: str, source: str) -> str:
    """저장할 영어 content. 실패하면 예외 — 호출한 쪽이 저장을 막는다."""
    return translate_content(content, source, STORAGE_LANGUAGE)


def _try(content: str, target: str) -> str | None:
    try:
        return translate_content(content, STORAGE_LANGUAGE, target)
    except (translate.TranslateError, TranslationUnavailable):
        return None


def _save(db: Session, action_id: int, language: str, content: str) -> None:
    # 같은 메모를 두 사람이 동시에 열면 같은 번역이 두 번 들어온다 — 먼저 들어온 것을 둔다
    db.execute(
        insert(ActionRecordTranslation)
        .values(action_id=action_id, language=language, content=content)
        .on_conflict_do_nothing()
    )


def warm_cache(db: Session, action: ActionRecord) -> None:
    """방금 저장한 조치의 다른 언어 번역을 미리 만든다. 실패한 언어는 건너뛴다(조회 때 다시 시도)."""
    targets = [lang for lang in SUPPORTED_LANGUAGES if lang != STORAGE_LANGUAGE]
    with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as pool:
        results = list(pool.map(lambda lang: _try(action.content, lang), targets))
    for lang, text in zip(targets, results):
        if text is not None:
            _save(db, action.action_id, lang, text)
    db.commit()


def localize(
    db: Session, actions: list[ActionRecord], language: str
) -> dict[int, tuple[str, str | None]]:
    """조치마다 (보여 줄 content, 그 content 의 언어). 언어가 None 이면 다국어 도입 전 기록(원문 그대로)."""
    shown: dict[int, tuple[str, str | None]] = {}
    need: list[ActionRecord] = []
    for a in actions:
        if a.source_language is None:
            shown[a.action_id] = (a.content, None)
        elif language == STORAGE_LANGUAGE:
            shown[a.action_id] = (a.content, STORAGE_LANGUAGE)
        else:
            need.append(a)
    if not need:
        return shown

    cached = {
        t.action_id: t.content
        for t in db.scalars(
            select(ActionRecordTranslation).where(
                ActionRecordTranslation.action_id.in_([a.action_id for a in need]),
                ActionRecordTranslation.language == language,
            )
        )
    }
    missing = [a for a in need if a.action_id not in cached]
    if missing:
        # 번역은 스레드에서(HTTP 만), DB 쓰기는 여기서 — 세션은 스레드 간에 나누지 않는다
        with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as pool:
            results = list(pool.map(lambda a: _try(a.content, language), missing))
        for a, text in zip(missing, results):
            if text is not None:
                _save(db, a.action_id, language, text)
                cached[a.action_id] = text
        db.commit()

    for a in need:
        if a.action_id in cached:
            shown[a.action_id] = (cached[a.action_id], language)
        else:
            shown[a.action_id] = (a.content, STORAGE_LANGUAGE)  # 번역 실패 — 영어 그대로
    return shown
