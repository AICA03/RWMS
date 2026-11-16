"""계정 언어 — 음성 메모를 어떤 언어로 듣고, 저장된 메모를 어떤 언어로 보여 줄지 정한다 (10-26).

코드는 ISO 639-1 두 글자(OpenAI 전사 API 의 language 값과 같다). 기본은 한국어 — 프론트
기본값과 맞춘다. 4종(ko·en·id·th)은 프론트와 확정한 목록이다 (API_REQUESTS.md 7절).

조치 메모는 영어(STORAGE_LANGUAGE)로 저장하고, 볼 때 보는 사람 언어로 번역한다 (11-16 팀 회의).
"""

from __future__ import annotations

DEFAULT_LANGUAGE = "ko"
STORAGE_LANGUAGE = "en"

# 번역 지시문에 들어가는 영어 이름.
LANGUAGE_NAMES = {
    "ko": "Korean",
    "en": "English",
    "id": "Indonesian",
    "th": "Thai",
}

SUPPORTED_LANGUAGES = tuple(LANGUAGE_NAMES)


def allowed_languages_of(role: str, allowed: list[str] | None) -> list[str]:
    """계정이 고를 수 있는 화면 언어. 관리자는 4종 전부(11-02 결정, 프론트 workerLanguages.ts 와 같음),
    작업자는 관리자가 정한 allowed_languages."""
    if role == "MANAGER":
        return list(SUPPORTED_LANGUAGES)
    return list(allowed or [])
