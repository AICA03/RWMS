"""음성 메모 전사(STT) 응답 모양 — frontend/API_REQUESTS.md 6절 (10-21)."""

from __future__ import annotations

from pydantic import BaseModel


class TranscriptOut(BaseModel):
    """전사 결과 — 초안일 뿐 저장되지 않는다(작업자가 고친 뒤 조치/노하우로 저장)."""

    text: str
    model: str
    language: str  # 이 언어로 들었다 — 계정 언어 (10-26)
