"""설정 — 공정별 결함 임계값 (11-27, 프론트 요청 · 노션 11/26 → 11/27 B안).

GET   /api/settings/defect-thresholds/processes   공정(RH·LH)별 결함 임계값 — 관리자는 전체, 작업자는 담당 공정
PATCH /api/settings/defect-thresholds/processes   관리자만. {process_ids:[…], thresholds:{C09:0.22, …}}
                                                   — 적은 코드만 그 공정들에 저장하고 과거 모델 판정을 다시 가른 뒤
                                                   GET 과 같은 모양으로 적용된 값을 돌려준다(동기). 작업자 403,
                                                   없는 공정 404, 모르는 코드·0~1 밖 422

프론트(`frontend/src/api/defectThresholds.ts`, 소민 11-27)가 공정 관리 화면과 판정 화면의 "기준" 선에 이 응답을 쓰고,
저장 응답을 받으면 `wd:defect-thresholds-applied` 로 그 공정의 판정을 다시 읽는다. 값의 출처·재적용 규칙은
services/defect_thresholds.py. 11-27 대호 판(서버 설정 조회만 · PATCH 501)을 대체한다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbDep, current_user
from app.services import defect_thresholds as dts

router = APIRouter(tags=["settings"])
PATH = "/api/settings/defect-thresholds/processes"


class ProcessThresholdsOut(BaseModel):
    process_id: int
    thresholds: dict[str, float]


class ProcessThresholdsListOut(BaseModel):
    processes: list[ProcessThresholdsOut]


class ProcessThresholdsPatch(BaseModel):
    process_ids: list[int] = Field(min_length=1)
    thresholds: dict[str, float] = Field(min_length=1)


def _visible_ids(db: DbDep, who: CurrentUser) -> list[int]:
    ids = dts.process_ids_of(db)
    if who.principal.is_manager:
        return ids
    return [pid for pid in ids if pid in who.principal.process_ids]


def _out(values: dict[int, dict[str, float]], ids: list[int]) -> ProcessThresholdsListOut:
    return ProcessThresholdsListOut(
        processes=[ProcessThresholdsOut(process_id=pid, thresholds=values[pid]) for pid in ids]
    )


@router.get(PATH, response_model=ProcessThresholdsListOut)
def list_process_thresholds(
    db: DbDep, who: Annotated[CurrentUser, Depends(current_user)]
) -> ProcessThresholdsListOut:
    ids = _visible_ids(db, who)
    return _out(dts.thresholds_for(db, ids), ids)


@router.patch(PATH, response_model=ProcessThresholdsListOut)
def update_process_thresholds(
    body: ProcessThresholdsPatch, db: DbDep, who: Annotated[CurrentUser, Depends(current_user)]
) -> ProcessThresholdsListOut:
    if not who.principal.is_manager or who.session.read_only:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "결함 임계값은 관리자만 바꿀 수 있습니다")
    bad = sorted(set(body.thresholds) - set(dts.CODES))
    if bad:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"임계값을 둘 수 있는 결함은 {' · '.join(dts.CODES)} 입니다: {bad}",
        )
    out_of_range = {c: v for c, v in body.thresholds.items() if not 0 <= v <= 1}
    if out_of_range:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"임계값은 0~1 사이여야 합니다: {out_of_range}"
        )
    known = set(dts.process_ids_of(db))
    missing = sorted(set(body.process_ids) - known)
    if missing:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"없는 공정입니다: {missing}")
    ids = list(dict.fromkeys(body.process_ids))
    values, _ = dts.save(db, ids, body.thresholds, who.user.user_id)
    # 응답은 GET 과 같은 범위(전 공정) — 화면이 바꾸지 않은 공정의 값도 그대로 들고 있어야 한다
    all_ids = dts.process_ids_of(db)
    return _out(dts.thresholds_for(db, all_ids), all_ids)
