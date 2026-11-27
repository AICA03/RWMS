"""판정 생성 서비스를 멈춘 상태에서 당일의 비드 연속 기록을 복원한다."""

from __future__ import annotations

import datetime as dt
import sys
from collections import defaultdict
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.models import DailyBeadObservation, Inspection, InspectionDefect, Process  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services.repeat_calls import KST, record_repeat_calls  # noqa: E402


def migrate(db: Session, work_date: dt.date) -> int | None:
    """빈 원장만 복원해 관측 수를 반환한다. 이미 운용 중인 원장이면 None을 반환한다."""
    db.execute(
        select(Process.process_id).order_by(Process.process_id).with_for_update(key_share=True)
    ).all()
    DailyBeadObservation.__table__.create(db.connection(), checkfirst=True)
    # 재실행으로 나중의 판정 뒤에 옛 판정을 붙이면 그날의 연속 순서가 뒤집힌다.
    if db.scalar(select(DailyBeadObservation.observation_id).limit(1)) is not None:
        return None

    start = dt.datetime.combine(work_date, dt.time(), KST).astimezone(dt.timezone.utc)
    scope = (
        Inspection.inspected_at >= start,
        Inspection.inspected_at < start + dt.timedelta(days=1),
        func.coalesce(Inspection.env_note, "").not_in(("DEMO_SITE", "DEMO_GENERATED")),
    )
    # 세트는 inspection.beads에 원본 비드별 판정이 있고, 단일 사진만 별도 결함 행을 쓴다.
    single_defects: dict[int, list[InspectionDefect]] = defaultdict(list)
    for defect in db.scalars(
        select(InspectionDefect).join(Inspection).where(*scope, Inspection.image_no.is_not(None))
    ):
        single_defects[defect.inspection_id].append(defect)
    for row in db.scalars(select(Inspection).where(*scope).order_by(Inspection.inspection_id)):
        record_repeat_calls(db, row, single_defects.get(row.inspection_id, []), notify=False)
    return db.execute(select(func.count()).select_from(DailyBeadObservation)).scalar_one()


def main() -> None:
    """운영 DB에서 기존 자동·수동 호출을 보존하고 원장 생성과 복원을 함께 커밋한다."""
    work_date = dt.datetime.now(KST).date()
    with SessionLocal.begin() as db:
        count = migrate(db, work_date)
    if count is None:
        print("이미 비드 연속 기록이 있어 기존 원장을 유지했습니다.")
    else:
        print(f"{work_date} 비드 관측 {count}건을 복원했습니다. 기존 호출은 보존했습니다.")


if __name__ == "__main__":
    main()
