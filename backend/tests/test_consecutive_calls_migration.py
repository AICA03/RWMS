"""메모리 DB에서 연속 결함 이관의 순서·당일 경계·재실행을 검증한다."""

import datetime as dt

from scripts.migrate_consecutive_calls import migrate
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.db.models import (
    DailyBeadObservation,
    Inspection,
    InspectionDefect,
    Process,
    SupervisorCall,
)


def test_rebuild_from_korean_day_once_without_replaying_or_changing_calls(monkeypatch):
    engine = create_engine("sqlite://")
    # 운영의 JSONB 열을 SQLite의 JSON 저장 형식으로 읽는다.
    monkeypatch.setattr(
        engine.dialect.type_compiler_cls,
        "visit_JSONB",
        lambda self, typ, **kw: "JSON",
        raising=False,
    )
    for model in (Process, Inspection, InspectionDefect, SupervisorCall):
        model.__table__.create(engine)
    day = dt.date(2026, 11, 27)
    at = dt.datetime(2026, 11, 27, 5, tzinfo=dt.timezone.utc)
    with Session(engine) as db:
        db.add_all([Process(process_id=1, code="RH"), Process(process_id=2, code="LH")])
        db.add(SupervisorCall(call_id=1, process_id=1, requested_by=7))

        def inspection(n, *, defect=True, process=1, sample=None, note=None, when=at, beads=None):
            db.add(
                Inspection(
                    inspection_id=n,
                    process_id=process,
                    sample_id=sample or f"sample-{n}",
                    status="DEFECT" if defect else "NORMAL",
                    beads=beads,
                    image_no=0 if beads is None else None,
                    inspected_at=when,
                    env_note=note,
                )
            )
            if defect and beads is None:
                db.add(
                    InspectionDefect(
                        inspection_id=n,
                        defect_code="C01",
                        probability=0.99,
                        is_over_threshold=True,
                    )
                )

        for n in range(1, 6):
            inspection(n, process=2)
        for n in range(6, 16):
            inspection(n, defect=n != 11)
        inspection(16, sample="sample-15", defect=False)
        inspection(17, defect=False, note="DEMO_SITE")
        inspection(18, defect=False, note="DEMO_GENERATED")
        inspection(19, defect=False, when=dt.datetime(2026, 11, 26, 14, 59, tzinfo=dt.timezone.utc))
        inspection(20, defect=False, when=dt.datetime(2026, 11, 27, 15, tzinfo=dt.timezone.utc))
        inspection(
            21,
            beads=[
                {
                    "bead_no": 2,
                    "status": "DEFECT",
                    "defects": [{"defect_code": "C09", "is_over_threshold": True}],
                }
            ],
        )
        db.commit()
        assert migrate(db, day) == 16
        db.commit()
        rows = db.scalars(
            select(DailyBeadObservation).order_by(DailyBeadObservation.observation_id)
        ).all()
        assert [row.inspection_id for row in rows] == [*range(1, 16), 21]
        assert rows[-2].streaks == {"C01": 4}
        assert rows[-1].streaks == {"C09": 1}
        assert db.scalar(select(func.count()).select_from(SupervisorCall)) == 1

        # 늦게 들어온 과거 판정이나 과거 확률 수정이 이관 전후의 실시간 순서를 뒤집지 않는다.
        inspection(22, defect=False)
        db.get(InspectionDefect, (15, "C01")).is_over_threshold = False
        db.commit()
        assert migrate(db, day) is None
        assert db.scalar(select(func.count()).select_from(DailyBeadObservation)) == 16
        assert rows[-2].streaks == {"C01": 4}
        assert db.get(SupervisorCall, 1).requested_by == 7
