"""LLM 호출 한 곳 — 보고서·인수인계 문장 생성(ReportAgent)만 쓴다 (ARCHITECTURE "자동화 수준", AIR-04).

프레임워크 없이 제공자 API 를 직접 부른다 (2026-09-17 결정). 제공자는 키로 고른다:
  LLM_PROVIDER=openai|anthropic — 비우면 OPENAI_API_KEY → ANTHROPIC_API_KEY 순으로 있는 것.
  OpenAI 는 번역·STT 와 같이 httpx 로 REST 를 직접 부르고, Anthropic 은 SDK(anthropic) 를 쓴다.
키가 없으면 None — 부르는 쪽이 근거 목록만으로 초안을 만든다. 판정에는 관여하지 않는다.

temperature 는 낮게 고정한다(요약·보고서는 같은 입력에 같은 글이 나와야 한다).
"""

from __future__ import annotations

import logging

import httpx

from app.env import env

log = logging.getLogger(__name__)

OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
OPENAI_DEFAULT_MODEL = "gpt-4.1-mini"
ANTHROPIC_DEFAULT_MODEL = "claude-sonnet-4-5"
TEMPERATURE = 0.2
TIMEOUT = 120.0
# 인수인계 초안이 한국어 3천 자를 넘기도 한다(11-06 실측 3,014자). 잘린 글은 쓰지 않으므로(아래) 넉넉히 둔다
DEFAULT_MAX_TOKENS = 8000


class Truncated(RuntimeError):
    """응답이 max_tokens 에서 잘렸다 — 뒷부분(미처리 작업 등)이 빠진 글은 초안으로 쓰지 않는다 (성우 리뷰 3, 11-10)."""


def provider() -> str | None:
    """쓸 제공자. 키가 하나도 없으면 None."""
    forced = env("LLM_PROVIDER")
    if forced in ("openai", "anthropic"):
        return forced if env(f"{forced.upper()}_API_KEY") else None
    if env("OPENAI_API_KEY"):
        return "openai"
    if env("ANTHROPIC_API_KEY"):
        return "anthropic"
    return None


def model_name(which: str) -> str:
    if which == "anthropic":
        # REPORT_AGENT_MODEL 은 10-21 부터 쓰던 이름 — 그대로 받는다
        return env("LLM_MODEL") or env("REPORT_AGENT_MODEL") or ANTHROPIC_DEFAULT_MODEL
    return env("LLM_MODEL") or OPENAI_DEFAULT_MODEL


def complete(
    prompt: str, *, system: str | None = None, max_tokens: int = DEFAULT_MAX_TOKENS
) -> str | None:
    """프롬프트 하나 → 글 하나. 키가 없거나 호출이 실패하거나 응답이 잘리면 None (예외를 밖으로 내지 않는다)."""
    which = provider()
    if which is None:
        return None
    try:
        if which == "openai":
            return _openai(prompt, system, max_tokens)
        return _anthropic(prompt, system, max_tokens)
    except Exception as exc:  # 네트워크·4xx·응답 형식 — 초안은 근거만으로 낸다
        log.warning("LLM 호출 실패(%s): %s", which, exc)
        return None


def _openai(prompt: str, system: str | None, max_tokens: int) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = httpx.post(
        OPENAI_CHAT_URL,
        headers={"Authorization": f"Bearer {env('OPENAI_API_KEY')}"},
        json={
            "model": model_name("openai"),
            "messages": messages,
            "temperature": TEMPERATURE,
            "max_tokens": max_tokens,
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    choice = response.json()["choices"][0]
    if choice.get("finish_reason") == "length":
        raise Truncated(f"max_tokens={max_tokens} 에서 잘림")
    return choice["message"]["content"].strip()


def _anthropic(prompt: str, system: str | None, max_tokens: int) -> str:
    import anthropic  # 지연 import — 키 없으면 패키지 로드 자체를 생략

    client = anthropic.Anthropic(api_key=env("ANTHROPIC_API_KEY"))
    kwargs = {"system": system} if system else {}
    response = client.messages.create(
        model=model_name("anthropic"),
        max_tokens=max_tokens,
        temperature=TEMPERATURE,
        messages=[{"role": "user", "content": prompt}],
        **kwargs,
    )
    if getattr(response, "stop_reason", None) == "max_tokens":
        raise Truncated(f"max_tokens={max_tokens} 에서 잘림")
    return "".join(block.text for block in response.content if block.type == "text").strip()
