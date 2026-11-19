"""Drive 수신함 상태 (11-11, services/drive_inbox.py).

GET  /api/drive-inbox        켜져 있는지 · 마지막 훑기 결과 · 최근 파일(보류 사유 포함). 관리자
POST /api/drive-inbox/poll   지금 한 번 훑는다 — 화면의 「시연 ▾ → Drive 사진 가져와 판정」(11-12). 조용해지기를
                             기다리지 않고 바로 묶는다. 응답 `inspection_ids` 가 이번에 만든 판정이다. 관리자

휴대폰에서 올린 사진이 판정으로 갔는지, 왜 보류됐는지 확인하는 곳이다. 판정 자체는 이력 화면에 나온다.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import DriveInboxFile
from app.services import drive_inbox

router = APIRouter(prefix="/api/drive-inbox", tags=["drive-inbox"])


class InboxFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    file_id: str
    name: str
    side: str
    taken_at: dt.datetime | None
    status: str  # DONE · HOLD · ERROR
    note: str | None
    sample_id: str | None
    inspection_id: int | None
    created_at: dt.datetime


class InboxStatusOut(BaseModel):
    enabled: bool
    disabled_reason: str | None  # 꺼져 있는 이유 (설정이 덜 됐을 때)
    running: bool
    poll_sec: float
    photos_per_sample: int  # 샘플 1개를 이루는 사진 수
    last_poll_at: dt.datetime | None
    last_error: str | None
    waiting: int  # 묶이기를 기다리는 사진 수 (마지막 훑기 기준)
    unsorted: int  # RH·LH 폴더 밖에 올라와 처리하지 않는 사진 수 (마지막 훑기 기준)
    held: int  # 마지막 훑기에서 보류한 사진 수
    inspection_ids: list[int]  # 마지막 훑기에서 만든 판정
    counts: dict[str, int]  # 상태별 누적 파일 수
    recent: list[InboxFileOut]


def _manager(who: Annotated[CurrentUser, Depends(current_user)]) -> CurrentUser:
    if not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Drive 수신함은 관리자만 볼 수 있습니다")
    return who


def _status(db: DbDep) -> InboxStatusOut:
    reason = drive_inbox.disabled_reason()
    st = drive_inbox.runner.status
    counts = dict(
        db.execute(
            select(DriveInboxFile.status, func.count()).group_by(DriveInboxFile.status)
        ).all()
    )
    recent = db.scalars(
        select(DriveInboxFile).order_by(DriveInboxFile.created_at.desc()).limit(30)
    ).all()
    return InboxStatusOut(
        enabled=reason is None,
        disabled_reason=reason,
        running=st.running,
        poll_sec=drive_inbox.POLL_SEC,
        photos_per_sample=drive_inbox.PHOTOS_PER_SAMPLE,
        last_poll_at=st.last_poll_at,
        last_error=st.last_error,
        waiting=st.last.waiting,
        unsorted=st.last.unsorted,
        held=st.last.held,
        inspection_ids=st.last.inspection_ids,
        counts={k: counts.get(k, 0) for k in ("DONE", "HOLD", "ERROR")},
        recent=[InboxFileOut.model_validate(r) for r in recent],
    )


@router.get("", response_model=InboxStatusOut)
def get_inbox(db: DbDep, _who: Annotated[CurrentUser, Depends(_manager)]) -> InboxStatusOut:
    return _status(db)


@router.post("/poll", response_model=InboxStatusOut)
def poll_inbox(db: DbDep, _who: Annotated[CurrentUser, Depends(_manager)]) -> InboxStatusOut:
    reason = drive_inbox.disabled_reason()
    if reason:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Drive 수신함이 꺼져 있습니다 — {reason}")
    try:
        drive_inbox.runner.poll_now(force=True)
    except Exception as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"Drive 를 읽지 못했습니다: {exc}"
        ) from exc
    return _status(db)
