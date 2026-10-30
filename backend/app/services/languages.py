"""계정 언어 — 음성 메모를 어떤 언어로 듣고, 저장된 메모를 어떤 언어로 보여 줄지 정한다 (10-26).

코드는 ISO 639-1 두 글자(OpenAI 전사 API 의 language 값과 같다). 기본은 한국어 — 프론트
기본값과 맞춘다. 6종(ko·en·id·th·km·si)은 10-22 프론트와 확정한 목록이다 (API_REQUESTS.md 7절).
"""

from __future__ import annotations

DEFAULT_LANGUAGE = "ko"

# 메모(조치 기록 content)는 영어로 저장하고, 볼 때 보는 사람 언어로 번역한다.
STORAGE_LANGUAGE = "en"

# 번역 지시문에 들어가는 영어 이름.
LANGUAGE_NAMES = {
    "ko": "Korean",
    "en": "English",
    "id": "Indonesian",
    "th": "Thai",
    "km": "Khmer",
    "si": "Sinhala",
}

SUPPORTED_LANGUAGES = tuple(LANGUAGE_NAMES)
