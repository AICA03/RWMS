"""한국 날짜별로 같은 공정·비드의 같은 결함이 새 제품 다섯 개에서 발생할 때 호출한다."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import DailyBeadDefect, Inspection, InspectionDefect, Process, SupervisorCall

KST = dt.timezone(dt.timedelta(hours=9))
CALL_INTERVAL = 5


def defect_positions(
    inspection: Inspection, defects: list[InspectionDefect]
) -> set[tuple[int, str]]:
    """세트는 개별 비드의 결함만, 단일 사진은 그 사진에 저장된 결함만 센다."""
    if inspection.image_missing:
        return set()
    if inspection.beads is not None:
        return {
            (bead["bead_no"], defect["defect_code"])
            for bead in inspection.beads
            for defect in bead["defects"]
            if defect["is_over_threshold"]
        }
    if inspection.image_no is None:
        return set()
    return {(inspection.image_no + 1, d.defect_code) for d in defects if d.is_over_threshold}


def record_repeat_calls(
    db: Session, inspection: Inspection, defects: list[InspectionDefect]
) -> None:
    """판정과 같은 트랜잭션에서 새 제품을 집계하고 5건 단위 호출을 기록한다."""
    positions = defect_positions(inspection, defects)
    if not positions:
        return
    day = inspection.inspected_at.astimezone(KST).date()
    process = inspection.process_id
    # 같은 공정의 두 판정이 동시에 4건을 보지 않게 한다. NO KEY UPDATE는 판정 FK 잠금과 호환된다.
    db.execute(
        select(Process.process_id)
        .where(Process.process_id == process)
        .with_for_update(key_share=True)
    )
    hit = DailyBeadDefect
    rows = [
        dict(
            work_date=day,
            process_id=process,
            bead_no=bead,
            defect_code=code,
            sample_id=inspection.sample_id,
            inspection_id=inspection.inspection_id,
        )
        for bead, code in sorted(positions)
    ]
    added = db.execute(
        insert(hit).values(rows).on_conflict_do_nothing().returning(hit.bead_no, hit.defect_code)
    ).all()
    if not added:
        return
    counts = db.execute(
        select(hit.bead_no, hit.defect_code, func.count())
        .where(
            hit.work_date == day,
            hit.process_id == process,
            tuple_(hit.bead_no, hit.defect_code).in_(added),
        )
        .group_by(hit.bead_no, hit.defect_code)
        .order_by(hit.bead_no, hit.defect_code)
    )
    for bead, code, count in counts:
        if count % CALL_INTERVAL == 0:
            db.add(
                SupervisorCall(
                    process_id=process,
                    inspection_id=inspection.inspection_id,
                    bead_no=bead,
                    defect_code=code,
                )
            )
