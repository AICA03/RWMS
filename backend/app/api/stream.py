"""스트림 시뮬레이션 조작 (FR-05).

POST /api/stream/start   N초마다 다음 샘플을 판정. 관리자만
POST /api/stream/stop    정지. 관리자만
GET  /api/stream/status  진행 상황. 로그인

새 판정을 받아 가는 쪽은 `GET /api/inspections?since_id=` 다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentUser, current_user
from app.schemas.stream import StreamStart, StreamStatusOut
from app.services.stream import StreamStatus, runner

router = APIRouter(prefix="/api/stream", tags=["stream"])


def _out(s: StreamStatus) -> StreamStatusOut:
    return StreamStatusOut(
        running=s.running,
        interval_sec=s.interval_sec,
        limit=s.limit,
        judged=s.judged,
        last_inspection_id=s.last_inspection_id,
        started_at=s.started_at,
        stopped_at=s.stopped_at,
        error=s.error,
    )


def _require_manager(who: CurrentUser) -> None:
    if not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "스트림 조작은 관리자만 할 수 있습니다")


@router.post("/start", response_model=StreamStatusOut)
def start(body: StreamStart, who: Annotated[CurrentUser, Depends(current_user)]) -> StreamStatusOut:
    _require_manager(who)
    try:
        return _out(runner.start(body.interval_sec, body.limit))
    except RuntimeError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e)) from e


@router.post("/stop", response_model=StreamStatusOut)
def stop(who: Annotated[CurrentUser, Depends(current_user)]) -> StreamStatusOut:
    _require_manager(who)
    return _out(runner.stop())


@router.get("/status", response_model=StreamStatusOut)
def get_status(_who: Annotated[CurrentUser, Depends(current_user)]) -> StreamStatusOut:
    return _out(runner.status)
