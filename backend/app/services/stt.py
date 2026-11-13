"""음성 메모 → 텍스트(STT). 작업자가 조치·메모를 말로 입력할 때 쓴다.

OpenAI 전사 API(`gpt-transcribe`)를 httpx로 직접 호출한다 — SDK를 따로
넣지 않은 건 배포 파드가 Python 3.8이라 SDK 버전 제약을 피하려는 것.
선택 근거는 신성우 공유본 `stt_mvp_share/docs/research/stt-comparison-2026-10-15.md` (10-15).
10-21 신성우 공유본(app/stt.py)을 services/ 로 옮겼다. 요청은 frontend/API_REQUESTS.md 6절.

10-30 기본 모델을 `gpt-4o-mini-transcribe` → `gpt-transcribe`로 바꿨다(10-29 무선 마이크 실험).
gpt-4o 계열은 `language`를 줘도 무시해 태국어 계정 녹음이 태국어로 안 나왔다(0/12). gpt-transcribe는
지정 언어를 지킨다(12/12). gpt-4o 계열·whisper-1은 2027-02-26 종료 예정이고 후속 권장 모델이 gpt-transcribe.

`OPENAI_API_KEY`가 없으면 `transcribe()`가 None을 돌려준다 — `report_agent.py`의
키-없음 스텁과 같은 패턴. 라우터는 이때 503을 돌려 화면이 수동 입력으로 넘어가게 한다.

결과 텍스트는 저장하지 않는다. 작업자가 확인·수정한 뒤 기존 조치/노하우 API로 저장한다
(조치 API 가 영어로 번역해 저장한다 — services/memo_translation.py).
"""

from __future__ import annotations

import os

import httpx

from app.env import env

OPENAI_TRANSCRIBE_URL = "https://api.openai.com/v1/audio/transcriptions"
# env() — 배포 .env 의 빈 값(`STT_MODEL=`)도 "안 정함"으로 본다. os.getenv 는 빈 문자열을 그대로 돌려줘 400 이 났다(11-12)
STT_MODEL = env("STT_MODEL", "gpt-transcribe")
STT_TIMEOUT_SECONDS = 30.0

# 언어별 현장 용어 힌트 — 비슷한 발음의 일반 단어로 바꿔 적는 걸 줄인다(예: cacat 결함 → catat 기록).
# 다른 언어 힌트를 붙이면 그 언어로 번역·받아 적는 일이 생겨(10-22 실측) 계정 언어 것만 쓴다.
# 목록에 없는 언어는 힌트 없이 보낸다. 아래 두 언어는 10-29 마이크 실험 초안 — 작업자 확인 전이라 확정 아님.
TERM_HINTS: dict[str, str] = {
    # dibuang(버림)·digerinda(그라인더로 갈아냄)는 10-29 녹음에서 틀려 추가.
    "id": "cacat, normal, lubang, porositas, retak, percikan, las, manik las, langkah, nomor, "
    "dibuang, digerinda",
    # 인도네시아어 힌트와 같은 뜻 12개 + ซ่อม(고침, 10-29 녹음에서 ส้ม 오렌지로 바뀜).
    # คราบ(얼룩)는 11-06 무선 마이크 녹음에서 ครับ(존댓말 어미)로 4/4 바뀌어 추가. 넣으면 ข้อ로 읽은 녹음도 คราบ로 적힌다.
    "th": "ข้อบกพร่อง, ปกติ, รู, รูพรุน, รอยร้าว, สะเก็ด, เชื่อม, แนวเชื่อม, ขั้นตอน, เบอร์, ทิ้ง, เจียร, ซ่อม, คราบ",
}

# gpt-transcribe는 언어를 languages[]로, 용어 힌트를 keywords[](단어마다 한 칸)로 받는다 — 이전 모델의
# language·prompt와 이름이 다르다. STT_MODEL을 이전 모델로 되돌려도 동작하게 둘 다 남겨 둔다.
KEYWORD_MODELS = ("gpt-transcribe",)


ECHO_MIN_CHARS = 12


def _prompt_for(language: str | None) -> str | None:
    return TERM_HINTS.get(language) if language else None


def _normalize(text: str) -> str:
    return "".join(ch for ch in text if ch.isalnum())


def _hint_terms(prompt: str) -> list[str]:
    return sorted(
        (t for t in (_normalize(p) for p in prompt.replace(".", ",").split(",")) if t),
        key=len,
        reverse=True,
    )


def _is_prompt_echo(text: str, prompt: str | None) -> bool:
    """말소리가 없으면 모델이 용어 힌트를 그대로 받아 적는다(2026-10-16 실측: 2초 시험음 →
    힌트 전문 반환). 모델이 용어를 일부 빼거나 순서를 바꿔 되울리기도 하므로(10-22 실측:
    '융합불량' 중복을 하나로 합쳐 돌려줌) 힌트 용어를 전부 지운 뒤 남는 글자가 거의 없으면 "말 없음"으로 본다.
    "기공"처럼 짧은 진짜 메모는 걸리지 않게 12자(공백·문장부호 제외) 길이 기준을 둔다.
    힌트는 계정 언어 것 하나만 보낸다(10-26) — 그 prompt 를 그대로 받는다."""
    if not prompt:
        return False
    normalized = _normalize(text)
    if len(normalized) < ECHO_MIN_CHARS:
        return False
    rest = normalized
    for term in _hint_terms(prompt):
        rest = rest.replace(term, "")
    return len(rest) <= 2


class SttError(Exception):
    """OpenAI 호출 실패(네트워크·인증·요금 한도 등). 라우터가 502로 바꾼다."""


def transcribe(
    audio: bytes, filename: str, content_type: str, language: str | None = None
) -> str | None:
    """녹음 파일 하나를 텍스트로 바꾼다. 키가 없으면 None, 말소리가 없으면 빈 문자열.

    language(계정 언어)를 주면 그 언어로만 듣는다 — 다른 언어로 번역해 적는 일을 막는다(10-26)."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    data = {"model": STT_MODEL, "response_format": "json"}
    prompt = _prompt_for(language)
    if STT_MODEL in KEYWORD_MODELS:
        if language:
            data["languages[]"] = [language]
        if prompt:
            data["keywords[]"] = [word.strip() for word in prompt.split(",") if word.strip()]
    else:
        if language:
            data["language"] = language
        if prompt:
            data["prompt"] = prompt

    try:
        response = httpx.post(
            OPENAI_TRANSCRIBE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            files={"file": (filename, audio, content_type)},
            data=data,
            timeout=STT_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        raise SttError(f"STT 서버에 연결하지 못했습니다: {exc}") from exc

    if response.status_code != 200:
        # 응답 본문은 넣지 않는다 — 401 본문에 키 일부가 섞여 나온다.
        raise SttError(f"STT 요청 실패 (HTTP {response.status_code})")
    text = response.json().get("text", "").strip()
    if _is_prompt_echo(text, prompt):
        return ""
    return text
