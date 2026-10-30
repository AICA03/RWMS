"""음성 메모 전사(STT) — 녹음 파일을 받아 텍스트로 돌려준다. 저장은 하지 않는다.

신성우 공유본(stt_mvp_share, 10-15)의 라우터를 이 저장소 규칙에 맞춰 옮겼다 (10-21):
경로 `/api/stt`(Vite 프록시가 `/api` 만 넘김), 인증은 `deps.current_user`, 스키마는 `schemas/stt.py`.
시험용 데모 페이지(`/stt/demo`)는 프론트에 음성 입력 버튼이 있어 옮기지 않았다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.api.deps import CurrentUser, current_user
from app.schemas.stt import TranscriptOut
from app.services import stt

router = APIRouter(prefix="/api/stt", tags=["stt"])

# 30초 메모는 webm/opus 기준 수백 KB다. 넉넉히 잡되 OpenAI 한도(25MB)보다 훨씬 작게.
MAX_AUDIO_BYTES = 5 * 1024 * 1024


def _is_audio(content_type: str | None) -> bool:
    # 일부 브라우저는 소리만 녹음해도 video/webm·video/mp4로 표시한다.
    return bool(content_type) and content_type.split(";")[0] in {
        "audio/webm",
        "audio/mp4",
        "audio/mpeg",
        "audio/wav",
        "audio/x-wav",
        "audio/ogg",
        "audio/m4a",
        "audio/x-m4a",
        "video/webm",
        "video/mp4",
    }


@router.post("/transcribe", response_model=TranscriptOut)
def transcribe_memo(
    audio: Annotated[UploadFile, File()],
    who: Annotated[CurrentUser, Depends(current_user)],
) -> TranscriptOut:
    # async가 아닌 일반 def — OpenAI 호출(최대 30초)을 FastAPI가 별도 스레드에서 돌려
    # 그동안 다른 요청이 막히지 않는다.
    if not _is_audio(audio.content_type):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"지원하지 않는 파일 형식입니다: {audio.content_type}",
        )

    data = audio.file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "녹음 파일이 비어 있습니다")
    if len(data) > MAX_AUDIO_BYTES:
        # 413은 상수 이름이 Starlette 버전마다 달라(REQUEST_ENTITY_TOO_LARGE→CONTENT_TOO_LARGE)
        # 배포 파드(py3.8, 구버전)와 로컬 양쪽에서 되도록 숫자로 쓴다.
        raise HTTPException(413, "녹음 파일이 너무 큽니다")

    try:
        text = stt.transcribe(
            data, audio.filename or "memo.webm", audio.content_type, language=who.user.language
        )
    except stt.SttError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc

    if text is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "음성 인식이 설정되지 않았습니다(OPENAI_API_KEY 없음) — 직접 입력해 주세요",
        )
    return TranscriptOut(text=text, model=stt.STT_MODEL, language=who.user.language)
