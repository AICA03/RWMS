"""같은 한국 날짜·공정·비드에서 같은 결함이 연속 다섯 제품마다 검출되면 호출한다."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import DailyBeadObservation, Inspection, InspectionDefect, SupervisorCall

KST = dt.timezone(dt.timedelta(hours=9))
CALL_INTERVAL = 5


def bead_observations(
    inspection: Inspection, defects: list[InspectionDefect]
) -> dict[int, set[str]]:
    """유효 비드별 검출 코드. 정상은 빈 집합, 보류·사진 누락은 관측에서 제외한다."""
    if inspection.image_missing:
        return {}
    if inspection.beads:
        return {
            bead["bead_no"]: (
                {d["defect_code"] for d in bead["defects"] if d["is_over_threshold"]}
                if bead["status"] == "DEFECT"
                else set()
            )
            for bead in inspection.beads
            if bead.get("status") in ("NORMAL", "DEFECT") and not bead.get("image_missing")
        }
    if inspection.image_no is None or inspection.status not in ("NORMAL", "DEFECT"):
        return {}
    codes = {d.defect_code for d in defects if d.is_over_threshold}
    return {inspection.image_no + 1: codes if inspection.status == "DEFECT" else set()}


def record_repeat_calls(
    db: Session, inspection: Inspection, defects: list[InspectionDefect], *, notify: bool = True
) -> None:
    """공정 행 잠금 안에서 최초 유효 제품을 집계한다. 이력 복원은 호출을 발행하지 않는다."""
    observations = bead_observations(inspection, defects)
    if not observations:
        return
    day = inspection.inspected_at.astimezone(KST).date()
    entry = DailyBeadObservation
    for bead_no, codes in observations.items():
        previous = (
            db.scalar(
                select(entry.streaks)
                .where(
                    entry.work_date == day,
                    entry.process_id == inspection.process_id,
                    entry.bead_no == bead_no,
                )
                .order_by(entry.observation_id.desc())
                .limit(1)
            )
            or {}
        )
        streaks = {code: previous.get(code, 0) + 1 for code in sorted(codes)}
        recorded = db.scalar(
            insert(entry)
            .values(
                work_date=day,
                process_id=inspection.process_id,
                bead_no=bead_no,
                sample_id=inspection.sample_id,
                inspection_id=inspection.inspection_id,
                streaks=streaks,
            )
            .on_conflict_do_nothing(
                index_elements=[entry.work_date, entry.process_id, entry.bead_no, entry.sample_id]
            )
            .returning(entry.observation_id)
        )
        if recorded is None or not notify:
            continue
        for code, count in streaks.items():
            if count % CALL_INTERVAL == 0:
                db.add(
                    SupervisorCall(
                        process_id=inspection.process_id,
                        inspection_id=inspection.inspection_id,
                        bead_no=bead_no,
                        defect_code=code,
                    )
                )
