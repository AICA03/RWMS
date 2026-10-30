"""문장 번역 — OpenAI 채팅 API 를 httpx 로 직접 부른다(SDK 없이 — 배포 파드 py3.8, stt.py 와 같다).

어떤 모델로 번역할지는 마이크 실험 뒤 정한다(10-22). 그때까지 임시로 싼 모델을 쓴다 —
바꿀 때는 TRANSLATE_MODEL 환경 변수만 고친다.

`OPENAI_API_KEY` 가 없으면 `translate()` 가 None 을 돌려준다(stt.py 와 같은 패턴).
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


def _instruction(source: str, target: str) -> str:
    # 10-22 실험에서 번역이 "크지 않다"를 "커서"로 뒤집은 일이 있었다 — 부정·숫자를 지키라고 못 박는다.
    return (
        f"Translate the following memo written by a welding factory worker "
        f"from {LANGUAGE_NAMES[source]} to {LANGUAGE_NAMES[target]}. "
        "Output only the translation. Do not add, omit, or soften anything. "
        "Keep negations, numbers, and process numbers exactly as written."
    )


def translate(text: str, source: str, target: str) -> str | None:
    """text 를 source 언어에서 target 언어로 바꾼다. 같은 언어면 부르지 않고 그대로 돌려준다."""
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
                    {"role": "system", "content": _instruction(source, target)},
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
