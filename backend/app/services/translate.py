"""문장 번역 — OpenAI 채팅 API 를 httpx 로 직접 부른다(SDK 없이 — 배포 파드 py3.8, stt.py 와 같다).

어떤 모델로 번역할지는 마이크 실험 뒤 정한다(10-22). 그때까지 임시로 싼 모델을 쓴다 —
바꿀 때는 TRANSLATE_MODEL 환경 변수만 고친다.

`OPENAI_API_KEY` 가 없으면 `translate()` 가 None 을 돌려준다(stt.py 와 같은 패턴).

지시문(11-16): 용접 현장 글이라는 것 + 글 종류(메모·공지·현장 지식) + 용어집.
메모가 영어로 저장돼 영어 한 단어만 보고 옮기면 뜻이 갈린다(예: grind → 음식을 갈다).
헷갈린 단어를 하나씩 못 박는 줄은 넣지 않는다 — 같은 오역이 여러 번 나오면 그때 추가한다.
"""

from __future__ import annotations

import os

import httpx

from app.services.languages import LANGUAGE_NAMES

OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
TRANSLATE_MODEL = os.getenv("TRANSLATE_MODEL", "gpt-4o-mini")
TRANSLATE_TIMEOUT_SECONDS = 30.0


class TranslateError(Exception):
    """OpenAI 호출 실패(네트워크·인증·요금 한도 등). 라우터가 502 로 바꾼다."""


# 용접 현장 글이라는 것 — 모든 번역에 붙는다.
DOMAIN = (
    "You translate text from a welding production line "
    "(arc welding, weld beads, grinding, rework, inspection). "
    "Every word refers to welding and metalworking on this line; read it in that sense."
)

# 글 종류마다 누가 쓴 어떤 글인지.
KINDS = {
    "memo": "The text is a short note written by a welding worker.",
    "notice": "The text is a notice posted by a manager to welding workers.",
    "knowhow": "The text is a field know-how entry written by an experienced welder.",
}

# 용어집 — (ko, en, id, th). 빈칸은 아직 정한 말이 없는 것(그 언어 쪽 줄은 지시문에 안 넣는다).
# id·th 는 stt.py TERM_HINTS(10-29 마이크 실험 초안, 작업자 확인 전)에서 옮겼다.
GLOSSARY_LANGUAGES = ("ko", "en", "id", "th")
GLOSSARY = (
    ("정상", "normal", "normal", "ปกติ"),
    ("기공", "porosity", "porositas", "รูพรุน"),
    ("크랙", "crack", "retak", "รอยร้าว"),
    # 용락·과볼록 id·th 는 화면 사전(frontend/src/i18n/dict.ts)과 같은 말 (11-19) — 빈칸이면 소리 나는 대로 옮겨 「Yongrak」이 된다
    ("용락", "burn-through", "tembus las", "เชื่อมทะลุ"),
    ("과볼록", "excessive convexity", "cembung berlebih", "นูนเกิน"),
    ("스패터", "spatter", "percikan", "สะเก็ด"),
    ("그라인딩", "grind", "digerinda", "เจียร"),
    ("비드", "weld bead", "manik las", "แนวเชื่อม"),
)


def _glossary_lines(source: str, target: str) -> list[str]:
    """두 언어 모두 정한 말이 있는 용어만 `원문 = 번역` 줄로."""
    i = GLOSSARY_LANGUAGES.index(source)
    j = GLOSSARY_LANGUAGES.index(target)
    return [f"{row[i]} = {row[j]}" for row in GLOSSARY if row[i] and row[j]]


def _instruction(source: str, target: str, kind: str) -> str:
    lines = [
        DOMAIN,
        f"{KINDS[kind]} Translate it from {LANGUAGE_NAMES[source]} to {LANGUAGE_NAMES[target]}.",
        "Output only the translation. Do not add, omit, or soften anything.",
        # 10-22 실험에서 번역이 "크지 않다"를 "커서"로 뒤집은 일이 있었다 — 부정·숫자를 지키라고 못 박는다.
        "Keep negations, numbers, and process numbers exactly as written.",
    ]
    glossary = _glossary_lines(source, target)
    if glossary:
        lines.append(
            f"Use these fixed terms ({LANGUAGE_NAMES[source]} = {LANGUAGE_NAMES[target]}):"
        )
        lines.extend(glossary)
    return "\n".join(lines)


def translate(text: str, source: str, target: str, kind: str = "memo") -> str | None:
    """text 를 source 언어에서 target 언어로 바꾼다. 같은 언어면 부르지 않고 그대로 돌려준다.

    kind 는 KINDS 의 키 — 메모(기본)·공지(notice)·현장 지식(knowhow)."""
    if source == target:
        return text
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        response = httpx.post(
            OPENAI_CHAT_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": TRANSLATE_MODEL,
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": _instruction(source, target, kind)},
                    {"role": "user", "content": text},
                ],
            },
            timeout=TRANSLATE_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        raise TranslateError(f"번역 서버에 연결하지 못했습니다: {exc}") from exc

    if response.status_code != 200:
        # 응답 본문은 넣지 않는다 — 401 본문에 키 일부가 섞여 나온다.
        raise TranslateError(f"번역 요청 실패 (HTTP {response.status_code})")
    return response.json()["choices"][0]["message"]["content"].strip()
