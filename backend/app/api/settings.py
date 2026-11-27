"""설정 조회 (11-27). 지금은 결함 코드별 임계값 하나뿐이다.

GET   /api/settings/defect-thresholds/processes   공정(RH·LH)별 결함 임계값 — 로그인한 누구나
PATCH /api/settings/defect-thresholds/processes   501 — 화면에서 바꿔 저장하는 기능은 아직 백엔드에 없다

프론트(`frontend/src/api/defectThresholds.ts`, 소민 11-27)가 공정 관리 화면과 판정 화면의 "기준" 선에 이 응답을 쓴다.
값의 출처는 서버 설정 `DISPLAY_THRESHOLDS`(services/ml_bridge.py · 11-27 팀장 결정) 하나라 모든 공정이 같은 값이고,
판정(`judgement.decide`)도 같은 값으로 가르므로 화면의 "기준 충족"과 서버 판정이 어긋나지 않는다. 저장은 공정별로
값을 두는 백엔드 기능이 들어올 때까지 501 로 거절한다 — 바뀐 것처럼 보이면 안 되기 때문이다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import Process
from app.services import ml_bridge

router = APIRouter(tags=["settings"])
PATH = "/api/settings/defect-thresholds/processes"
# 화면이 받는 네 코드 (frontend/src/api/defectThresholdValues.ts 의 DEFECT_THRESHOLD_CODES 와 같다)
CODES = ("C08", "C09", "C05", "C01")


class ProcessThresholdsOut(BaseModel):
    process_id: int
    thresholds: dict[str, float]


class ProcessThresholdsListOut(BaseModel):
    processes: list[ProcessThresholdsOut]


def current_thresholds() -> dict[str, float]:
    """지금 판정에 쓰는 코드별 임계값 — 설정에 적힌 코드는 그 값, 나머지는 공통값."""
    return {code: ml_bridge.DISPLAY_THRESHOLDS.get(code, ml_bridge.DISPLAY_THRESHOLD) for code in CODES}


@router.get(PATH, response_model=ProcessThresholdsListOut)
def list_process_thresholds(
    db: DbDep, _: Annotated[CurrentUser, Depends(current_user)]
) -> ProcessThresholdsListOut:
    thresholds = current_thresholds()
    ids = db.scalars(select(Process.process_id).order_by(Process.process_id)).all()
    return ProcessThresholdsListOut(
        processes=[ProcessThresholdsOut(process_id=pid, thresholds=thresholds) for pid in ids]
    )


@router.patch(PATH)
def update_process_thresholds(_: Annotated[CurrentUser, Depends(current_user)]) -> None:
    raise HTTPException(
        status.HTTP_501_NOT_IMPLEMENTED,
        "공정별 임계값 저장은 아직 백엔드에 없습니다. 지금 기준은 서버 설정(DISPLAY_THRESHOLDS)입니다",
    )
