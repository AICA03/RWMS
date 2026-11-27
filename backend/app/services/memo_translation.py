"""조치 기록(메모)의 다국어 처리 — 영어로 저장, 보는 사람 언어로 볼 때 번역 (11-16 팀 회의).

흐름
  저장: 작업자가 쓴 content(계정 언어)를 영어로 번역해 action_record.content 에 두고 `content_language='en'`,
        `source_language`(= 작성 계정 언어)를 남긴다. 번역이 실패하면 저장하지 않는다 — 화면에 쓴 글이 남아
        있어 다시 누르면 된다. 다른 언어를 미리 만들지는 않는다.
  조회: 보는 사람 계정 언어가 content_language 와 같으면 그대로. 다르면 action_record_translation 에 있는 번역을
        쓰고, 없으면 그때 번역해 저장한 뒤 돌려준다. 번역이 안 되면 저장된 글을 그대로 보여 준다(화면이 깨지지 않게).
  content_language 가 영어가 아닌 기록(11-16 전에 쓴 언어 그대로 저장된 것)도 같은 규칙으로 그 언어에서 번역한다.
  content_language 가 NULL 이면 언어를 모르는 기록(다국어 도입 전·시연 데이터) — 번역 없이 원문.

화면이 content 앞에 붙이는 표시(`[판정:결함]`, `[변경 사유]`, `(메모 없음)`)는 번역하지 않는다 —
프론트가 이 표시로 판정을 읽어 낸다(frontend/src/pages/result-model.ts parseContent).
"""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import ActionRecord, ActionRecordTranslation
from app.services import translate
from app.services.languages import STORAGE_LANGUAGE

# 번역하지 않고 그대로 두는 표시. 대괄호 표시 전부 + 빈 메모 자리표시.
MARKER = re.compile(r"(\[[^\]\n]*\]|\(메모 없음\))")

# 목록 화면에서 번역이 한꺼번에 필요할 때 동시에 보내는 수.
MAX_PARALLEL = 8

# 번역에 실패한 (조치, 언어)를 다시 번역해 보기까지 기다리는 시간. 실패는 저장하지 않으므로, 이게 없으면 번역
# 서버가 죽어 있는 동안 그 메모를 여는 조회마다 번역을 다시 불렀다(건당 최대 30초, 11-20 백엔드 점검 M5).
# 프로세스마다 따로 기억한다 — 재시작하면 잊는다.
RETRY_AFTER_SEC = 600
_failed_at: dict[tuple[int, str], float] = {}


class TranslationUnavailable(Exception):
    """OPENAI_API_KEY 가 없다. 조회에서는 원문으로 대신한다."""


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


def _try(content: str, source: str, target: str) -> str | None:
    try:
        return translate_content(content, source, target)
    except (translate.TranslateError, TranslationUnavailable):
        return None


def _save(db: Session, action_id: int, language: str, content: str) -> None:
    # 같은 메모를 두 사람이 동시에 열면 같은 번역이 두 번 들어온다 — 먼저 들어온 것을 둔다
    db.execute(
        insert(ActionRecordTranslation)
        .values(action_id=action_id, language=language, content=content)
        .on_conflict_do_nothing()
    )


def localize(
    db: Session, actions: list[ActionRecord], language: str
) -> dict[int, tuple[str, str | None]]:
    """조치마다 (보여 줄 content, 그 content 의 언어). 언어가 None 이면 언어를 모르는 기록(원문 그대로).

    보는 사람 언어와 다른 기록만 번역한다 — 저장된 번역이 있으면 그걸, 없으면 지금 번역해 저장한다.
    """
    shown: dict[int, tuple[str, str | None]] = {}
    need: list[ActionRecord] = []
    for a in actions:
        if a.content_language is None or a.content_language == language:
            shown[a.action_id] = (a.content, a.content_language)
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
    now = time.monotonic()
    missing = [
        a
        for a in need
        if a.action_id not in cached
        and now - _failed_at.get((a.action_id, language), -RETRY_AFTER_SEC) >= RETRY_AFTER_SEC
    ]
    if missing:
        # 번역은 스레드에서(HTTP 만), DB 쓰기는 여기서 — 세션은 스레드 간에 나누지 않는다
        with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as pool:
            results = list(
                pool.map(lambda a: _try(a.content, a.content_language, language), missing)
            )
        for a, text in zip(missing, results):
            if text is not None:
                _save(db, a.action_id, language, text)
                cached[a.action_id] = text
                _failed_at.pop((a.action_id, language), None)
            else:
                _failed_at[(a.action_id, language)] = now
        db.commit()

    for a in need:
        if a.action_id in cached:
            shown[a.action_id] = (cached[a.action_id], language)
        else:
            shown[a.action_id] = (a.content, a.content_language)  # 번역 실패 — 원문 그대로
    return shown
