"""스트림 시뮬레이션 조작 (FR-05).

POST /api/stream/start   N초마다 다음 샘플을 판정. 시연 환경의 관리자
POST /api/stream/stop    정지. 시연 환경의 관리자
GET  /api/stream/status  진행 상황. 시연 환경의 관리자

새 판정을 받아 가는 쪽은 `GET /api/inspections?since_id=` 다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentUser, require_demo_manager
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


@router.post("/start", response_model=StreamStatusOut)
def start(
    body: StreamStart, _who: Annotated[CurrentUser, Depends(require_demo_manager)]
) -> StreamStatusOut:
    try:
        return _out(runner.start(body.interval_sec, body.limit, body.process_ids))
    except RuntimeError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e)) from e


@router.post("/stop", response_model=StreamStatusOut)
def stop(_who: Annotated[CurrentUser, Depends(require_demo_manager)]) -> StreamStatusOut:
    return _out(runner.stop())


@router.get("/status", response_model=StreamStatusOut)
def get_status(_who: Annotated[CurrentUser, Depends(require_demo_manager)]) -> StreamStatusOut:
    return _out(runner.status)
