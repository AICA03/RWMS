"""외부 서버 없이 한국 날짜별 반복 결함 집계와 관리자 호출 사유를 검증한다."""

import datetime as dt
from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.models import DailyBeadDefect, Inspection, InspectionDefect, Process, WeldSample
from app.schemas.calls import CallCreate, CallOut
from app.services import defect_thresholds, inspections
from app.services.judgement import DefectProbability
from app.services.ml_bridge import ChannelResult
from app.services.repeat_calls import defect_positions, record_repeat_calls

BEFORE_MIDNIGHT = dt.datetime(2026, 11, 27, 14, 59, tzinfo=dt.timezone.utc)
MIDNIGHT = dt.datetime(2026, 11, 27, 15, tzinfo=dt.timezone.utc)


@pytest.fixture
def ledger():
    engine = create_engine("sqlite://")
    Process.__table__.create(engine)
    DailyBeadDefect.__table__.create(engine)
    # 판정 생성 함수가 마지막에 커밋할 호출은 session.new에서 관찰한다.
    with Session(engine, autoflush=False) as session:
        session.execute(
            Process.__table__.insert(),
            [{"process_id": 1, "code": "RH"}, {"process_id": 2, "code": "LH"}],
        )
        yield session
    engine.dispose()


def inspect_product(ledger, product, *, at=BEFORE_MIDNIGHT, process=1, bead=2, codes=("C01",)):
    inspection = Inspection(
        inspection_id=product,
        sample_id=f"part-{product}",
        inspected_at=at,
        process_id=process,
        image_no=bead - 1,
        image_missing=False,
    )
    defects = [InspectionDefect(defect_code=code, is_over_threshold=True) for code in codes]
    record_repeat_calls(ledger, inspection, defects)


def test_calls_on_each_fifth_distinct_product_even_if_previous_call_is_unseen(ledger):
    for product in range(1, 17):
        inspect_product(ledger, product)
        inspect_product(ledger, product)
        assert sorted(c.inspection_id for c in ledger.new) == list(range(5, product + 1, 5))
    assert all(
        c.requested_by is None and c.bead_no == 2 and c.defect_code == "C01" for c in ledger.new
    )


def test_separate_process_bead_defect_and_korean_day(ledger):
    for product in range(1, 5):
        inspect_product(ledger, product)
    inspect_product(ledger, 5, process=2)
    inspect_product(ledger, 6, bead=1)
    inspect_product(ledger, 7, codes=("C09",))
    inspect_product(ledger, 8, at=MIDNIGHT)
    assert not ledger.new
    inspect_product(ledger, 9)
    for product in range(1, 5):
        inspect_product(ledger, product, at=MIDNIGHT)
    assert sorted(c.inspection_id for c in ledger.new) == [4, 9]


def test_two_defects_on_same_product_can_each_trigger_a_call(ledger):
    for product in range(1, 6):
        inspect_product(ledger, product, codes=("C01", "C09"))
    assert sorted((c.inspection_id, c.defect_code) for c in ledger.new) == [(5, "C01"), (5, "C09")]


def test_set_uses_each_beads_positive_labels_and_single_image_shares_the_product_key(ledger):
    defect = {"defect_code": "C01", "is_over_threshold": True}
    set_result = Inspection(
        inspection_id=70,
        sample_id="part-1",
        process_id=1,
        inspected_at=BEFORE_MIDNIGHT,
        beads=[
            {"bead_no": 1, "defects": [{**defect, "is_over_threshold": False}]},
            {"bead_no": 2, "defects": [defect, defect]},
        ],
    )
    assert defect_positions(set_result, []) == {(2, "C01")}
    record_repeat_calls(ledger, set_result, [])
    for product in range(1, 5):
        inspect_product(ledger, product)
    assert not ledger.new
    inspect_product(ledger, 5)
    assert [c.inspection_id for c in ledger.new] == [5]
    set_result.image_missing = True
    assert not defect_positions(set_result, [])
    assert not defect_positions(
        Inspection(image_no=None), [InspectionDefect(is_over_threshold=True)]
    )


def test_only_server_generated_calls_have_a_reason():
    fields = dict(call_id=1, inspection_id=5, process_id=1, requested_at=MIDNIGHT, seen_at=None)
    assert CallOut(**fields, requested_by=10).model_dump()["reason"] is None
    auto = CallOut(**fields, requested_by=None, bead_no=2, defect_code="C01")
    assert auto.model_dump()["reason"] == "동일 결함 5건 발생"
    for field, value in (
        ("reason", "사유"),
        ("requested_by", None),
        ("bead_no", 2),
        ("defect_code", "C01"),
    ):
        with pytest.raises(ValidationError):
            CallCreate.model_validate({"process_id": 1, "inspection_id": 5, field: value})


@pytest.mark.parametrize("historical", [False, True])
def test_live_judgement_records_calls_before_commit_and_historical_import_skips_them(
    monkeypatch, historical
):
    session = Mock(spec=Session)
    defect = DefectProbability("C01", "Porosity", 0.9, True)
    result = ChannelResult("DEFECT", 0.9, 0.8, is_stub=False, defects=[defect])
    monkeypatch.setattr(inspections, "classify_image", lambda *a, **k: result)
    monkeypatch.setattr(inspections, "_photo_path", lambda path: path)
    # 공정별 임계값 조회(11-27)는 진짜 세션이 필요하다 — 여기선 Mock 세션이라 건너뛴다
    monkeypatch.setattr(defect_thresholds, "per_code_for", lambda db, pid: {})

    def record(db, inspection, defects):
        assert db is session
        session.flush.assert_called_once()
        session.commit.assert_not_called()
        assert defect_positions(inspection, defects) == {(1, "C01"), (2, "C01")}

    recorder = Mock(side_effect=record)
    monkeypatch.setattr(inspections, "record_repeat_calls", recorder)
    sample = WeldSample(sample_id="part-1", image_paths=["one.jpg", "two.jpg"])
    inspections.judge_sample(session, sample, 1, historical=historical)
    assert recorder.call_count == (0 if historical else 1)
    session.commit.assert_called_once()
