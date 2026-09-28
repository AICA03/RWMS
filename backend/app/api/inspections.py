"""판정 생성·조회(FR-02·03·14), 심각도 입력(FR-04), 조치기록(FR-06).

이미지 채널만 다룬다 — 오디오·센서는 아직 없다(`audio_missing`·
`sensor_missing`이 항상 True). ml 연결은 지금 더미다
(`app/services/ml_bridge.py` 참고, backend가 아직 ML 의존성을 안 씀).
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.api.samples import image_urls
from app.db.access import require_process, scope_inspections
from app.db.models import ActionRecord, Inspection, InspectionDefect, Task, WeldSample
from app.schemas.inspections import (
    ActionCreate,
    ActionOut,
    DefectProbabilityOut,
    InspectionCreate,
    InspectionOut,
    SeverityUpdate,
)
from app.services.ml_bridge import DEFECT_NAMES, classify_image

router = APIRouter(prefix="/api/inspections", tags=["inspections"])


def _to_out(
    inspection: Inspection,
    defects: list[InspectionDefect],
    sample: WeldSample | None,
    stub_note: str | None = None,
) -> InspectionOut:
    return InspectionOut(
        inspection_id=inspection.inspection_id,
        sample_id=inspection.sample_id,
        process_id=inspection.process_id,
        status=inspection.status,
        threshold=float(inspection.threshold) if inspection.threshold is not None else None,
        is_conflict=inspection.is_conflict,
        inspected_at=inspection.inspected_at,
        image_score=float(inspection.image_score) if inspection.image_score is not None else None,
        image_missing=inspection.image_missing,
        audio_score=float(inspection.audio_score) if inspection.audio_score is not None else None,
        audio_missing=inspection.audio_missing,
        sensor_score=float(inspection.sensor_score)
        if inspection.sensor_score is not None
        else None,
        sensor_missing=inspection.sensor_missing,
        severity_grade=inspection.severity_grade,
        severity_note=inspection.severity_note,
        defects=[
            DefectProbabilityOut(
                defect_code=d.defect_code,
                name=DEFECT_NAMES.get(d.defect_code, d.defect_code),
                probability=float(d.probability),
                is_over_threshold=d.is_over_threshold,
            )
            for d in defects
        ],
        image_urls=image_urls(sample) if sample is not None else [],
        stub_note=stub_note,
    )


@router.post("", response_model=InspectionOut, status_code=status.HTTP_201_CREATED)
def create_inspection(
    payload: InspectionCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> InspectionOut:
    require_process(who.principal, payload.process_id)

    sample = db.get(WeldSample, payload.sample_id)
    if sample is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "샘플을 찾을 수 없습니다")

    image_paths = [Path(p) for p in (sample.image_paths or [])]
    result = classify_image(image_paths)

    inspection = Inspection(
        sample_id=sample.sample_id,
        process_id=payload.process_id,
        status=result.status,
        threshold=result.threshold if result.threshold is not None else 0.800,
        is_conflict=False,
        image_score=result.image_score,
        image_missing=not image_paths,
        audio_missing=True,
        sensor_missing=True,
    )
    db.add(inspection)
    db.flush()  # inspection_id 확보(아직 커밋 전)

    if inspection.status in ("DEFECT", "HOLD"):
        # 결함·판단보류 판정만 TASK가 생긴다(설계서 3.5, FR-24) — 정상은 안 만듦.
        db.add(Task(inspection_id=inspection.inspection_id))

    defect_rows = [
        InspectionDefect(
            inspection_id=inspection.inspection_id,
            defect_code=d.defect_code,
            probability=d.probability,
            is_over_threshold=d.is_over_threshold,
        )
        for d in result.defects
    ]
    db.add_all(defect_rows)
    db.commit()
    db.refresh(inspection)

    return _to_out(inspection, defect_rows, sample, stub_note=result.note)


@router.get("", response_model=list[InspectionOut])
def list_inspections(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
    limit: int = 50,
    offset: int = 0,
) -> list[InspectionOut]:
    stmt = scope_inspections(select(Inspection), who.principal)
    stmt = stmt.order_by(Inspection.inspected_at.desc()).offset(offset).limit(min(limit, 200))
    inspections = list(db.scalars(stmt))
    if not inspections:
        return []

    ids = [i.inspection_id for i in inspections]
    defects = list(
        db.scalars(select(InspectionDefect).where(InspectionDefect.inspection_id.in_(ids)))
    )
    by_inspection: dict[int, list[InspectionDefect]] = {}
    for d in defects:
        by_inspection.setdefault(d.inspection_id, []).append(d)
    samples = {
        smp.sample_id: smp
        for smp in db.scalars(
            select(WeldSample).where(WeldSample.sample_id.in_({i.sample_id for i in inspections}))
        )
    }

    return [
        _to_out(i, by_inspection.get(i.inspection_id, []), samples.get(i.sample_id))
        for i in inspections
    ]


@router.get("/{inspection_id}", response_model=InspectionOut)
def get_inspection(
    inspection_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> InspectionOut:
    stmt = scope_inspections(
        select(Inspection).where(Inspection.inspection_id == inspection_id), who.principal
    )
    inspection = db.scalar(stmt)
    if inspection is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "판정을 찾을 수 없거나 담당 공정 밖입니다")

    defects = list(
        db.scalars(select(InspectionDefect).where(InspectionDefect.inspection_id == inspection_id))
    )
    return _to_out(inspection, defects, db.get(WeldSample, inspection.sample_id))


@router.patch("/{inspection_id}/severity", response_model=InspectionOut)
def update_severity(
    inspection_id: int,
    payload: SeverityUpdate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> InspectionOut:
    inspection = db.get(Inspection, inspection_id)
    if inspection is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "판정을 찾을 수 없습니다")
    require_process(who.principal, inspection.process_id)

    inspection.severity_grade = payload.severity_grade
    inspection.severity_note = payload.severity_note
    inspection.severity_by = who.user.user_id
    inspection.severity_at = dt.datetime.now(dt.timezone.utc)
    db.commit()
    db.refresh(inspection)

    defects = list(
        db.scalars(select(InspectionDefect).where(InspectionDefect.inspection_id == inspection_id))
    )
    return _to_out(inspection, defects, db.get(WeldSample, inspection.sample_id))


@router.post(
    "/{inspection_id}/actions", response_model=ActionOut, status_code=status.HTTP_201_CREATED
)
def create_action(
    inspection_id: int,
    payload: ActionCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> ActionOut:
    inspection = db.get(Inspection, inspection_id)
    if inspection is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "판정을 찾을 수 없습니다")
    require_process(who.principal, inspection.process_id)

    action = ActionRecord(
        inspection_id=inspection_id,
        content=payload.content,
        param_before=payload.param_before,
        param_after=payload.param_after,
        result_status=payload.result_status,
        performed_by=who.user.user_id,
    )
    db.add(action)

    # 조치기록 저장은 TASK 확인 경로 2가지 중 하나다(설계서 3.5) — 아직 확인 안 된
    # TASK만 여기서 자동으로 넘긴다.
    task = db.scalar(select(Task).where(Task.inspection_id == inspection_id))
    if task is not None and task.status == "NEW":
        task.status = "ACKNOWLEDGED"
        task.acknowledged_by = who.user.user_id
        task.acknowledged_at = dt.datetime.now(dt.timezone.utc)
        task.ack_source = "ACTION_SAVED"

    db.commit()
    db.refresh(action)
    return ActionOut.model_validate(action)
