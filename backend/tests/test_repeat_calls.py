"""외부 서버 없이 비드별 연속 결함과 관리자 호출 사유를 검증한다."""

import datetime as dt
from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.models import DailyBeadObservation, Inspection, InspectionDefect, Process, WeldSample
from app.schemas.calls import CallCreate, CallOut
from app.services import defect_thresholds, inspections
from app.services.judgement import DefectProbability
from app.services.ml_bridge import ChannelResult
from app.services.repeat_calls import bead_observations, record_repeat_calls

BEFORE_MIDNIGHT = dt.datetime(2026, 11, 27, 14, 59, tzinfo=dt.timezone.utc)
MIDNIGHT = dt.datetime(2026, 11, 27, 15, tzinfo=dt.timezone.utc)


@pytest.fixture
def ledger():
    engine = create_engine("sqlite://")
    Process.__table__.create(engine)
    DailyBeadObservation.__table__.create(engine)
    # 판정 생성 함수가 마지막에 커밋할 호출은 session.new에서 관찰한다.
    with Session(engine, autoflush=False) as session:
        session.execute(
            Process.__table__.insert(),
            [{"process_id": 1, "code": "RH"}, {"process_id": 2, "code": "LH"}],
        )
        yield session
    engine.dispose()


def inspect_product(
    ledger,
    product,
    *,
    at=BEFORE_MIDNIGHT,
    process=1,
    bead=2,
    codes=("C01",),
    inspection_id=None,
    notify=True,
):
    inspection = Inspection(
        inspection_id=product if inspection_id is None else inspection_id,
        sample_id=f"part-{product}",
        inspected_at=at,
        process_id=process,
        image_no=bead - 1,
        image_missing=False,
        status="DEFECT" if codes else "NORMAL",
    )
    defects = [InspectionDefect(defect_code=code, is_over_threshold=True) for code in codes]
    record_repeat_calls(ledger, inspection, defects, notify=notify)


def test_calls_on_each_fifth_distinct_product_even_if_previous_call_is_unseen(ledger):
    for product in range(1, 17):
        inspect_product(ledger, product)
        inspect_product(ledger, product)
        assert sorted(c.inspection_id for c in ledger.new) == list(range(5, product + 1, 5))
    assert all(
        c.requested_by is None and c.bead_no == 2 and c.defect_code == "C01" for c in ledger.new
    )


@pytest.mark.parametrize("repeat_codes", [("C01",), ()], ids=["same-result", "different-result"])
def test_same_products_later_reinspection_does_not_change_the_streak(ledger, repeat_codes):
    for product in range(1, 5):
        inspect_product(ledger, product)
    inspect_product(ledger, 2, inspection_id=5, codes=repeat_codes)
    assert not ledger.new
    inspect_product(ledger, 5, inspection_id=6)
    assert [c.inspection_id for c in ledger.new] == [6]


@pytest.mark.parametrize("interrupting_codes", [(), ("C09",)], ids=["normal", "other-defect"])
def test_interruption_restarts_the_five_product_streak(ledger, interrupting_codes):
    for product in range(1, 5):
        inspect_product(ledger, product)
    inspect_product(ledger, 5, codes=interrupting_codes)
    for product in range(6, 10):
        inspect_product(ledger, product)
    assert not ledger.new
    inspect_product(ledger, 10)
    assert [(c.inspection_id, c.defect_code) for c in ledger.new] == [(10, "C01")]


def test_other_processes_and_beads_do_not_interrupt_the_streak(ledger):
    for product in range(1, 5):
        inspect_product(ledger, product)
    inspect_product(ledger, 5, process=2, codes=())
    inspect_product(ledger, 6, bead=1, codes=())
    inspect_product(ledger, 7)
    assert [(c.inspection_id, c.process_id, c.bead_no) for c in ledger.new] == [(7, 1, 2)]


def test_streak_restarts_at_korean_midnight(ledger):
    for product in range(1, 5):
        inspect_product(ledger, product)
    for product in range(5, 9):
        inspect_product(ledger, product, at=MIDNIGHT)
    assert not ledger.new
    inspect_product(ledger, 9, at=MIDNIGHT)
    assert [c.inspection_id for c in ledger.new] == [9]


def test_backfill_carries_streaks_forward_without_replaying_existing_alerts(ledger):
    for product in range(1, 10):
        inspect_product(ledger, product, notify=False)
    assert not ledger.new
    inspect_product(ledger, 10)
    assert [c.inspection_id for c in ledger.new] == [10]


def test_two_defects_on_same_product_can_each_trigger_a_call(ledger):
    for product in range(1, 6):
        inspect_product(ledger, product, codes=("C01", "C09"))
    assert sorted((c.inspection_id, c.defect_code) for c in ledger.new) == [(5, "C01"), (5, "C09")]


def test_missing_one_of_two_labels_only_breaks_that_labels_streak(ledger):
    for product in range(1, 5):
        inspect_product(ledger, product, codes=("C01", "C09"))
    inspect_product(ledger, 5, codes=("C09",))
    for product in range(6, 11):
        inspect_product(ledger, product, codes=("C01", "C09"))
    assert sorted((c.inspection_id, c.defect_code) for c in ledger.new) == [
        (5, "C09"),
        (10, "C01"),
        (10, "C09"),
    ]


def test_set_uses_each_beads_positive_labels_and_single_image_shares_the_product_key(ledger):
    defect = {"defect_code": "C01", "is_over_threshold": True}
    set_result = Inspection(
        inspection_id=1,
        sample_id="part-1",
        process_id=1,
        inspected_at=BEFORE_MIDNIGHT,
        status="DEFECT",
        beads=[
            {"bead_no": 1, "status": "NORMAL", "defects": [{**defect, "is_over_threshold": False}]},
            {"bead_no": 2, "status": "DEFECT", "defects": [defect, defect]},
        ],
    )
    assert bead_observations(set_result, []) == {1: set(), 2: {"C01"}}
    record_repeat_calls(ledger, set_result, [])
    for product in range(1, 5):
        inspect_product(ledger, product, inspection_id=product + 1)
    assert not ledger.new
    inspect_product(ledger, 5, inspection_id=6)
    assert [c.inspection_id for c in ledger.new] == [6]
    set_result.image_missing = True
    assert not bead_observations(set_result, [])
    assert not bead_observations(
        Inspection(image_no=None, status="DEFECT"), [InspectionDefect(is_over_threshold=True)]
    )


@pytest.mark.parametrize("missing", [False, True], ids=["hold", "missing-image"])
def test_unjudged_bead_neither_interrupts_nor_advances_streak(ledger, missing):
    for product in range(1, 5):
        inspect_product(ledger, product)
    unjudged = Inspection(
        inspection_id=5,
        sample_id="part-5",
        process_id=1,
        inspected_at=BEFORE_MIDNIGHT,
        image_no=1,
        image_missing=missing,
        status="DEFECT" if missing else "HOLD",
    )
    defects = [InspectionDefect(defect_code="C01", is_over_threshold=True)]
    assert bead_observations(unjudged, defects) == {}
    record_repeat_calls(ledger, unjudged, defects)
    assert not ledger.new
    inspect_product(ledger, 5, inspection_id=6)
    assert [c.inspection_id for c in ledger.new] == [6]


def test_set_with_defect_on_other_bead_breaks_normal_beads_streak(ledger):
    for product in range(1, 5):
        inspect_product(ledger, product)
    defect = {"defect_code": "C01", "is_over_threshold": True}
    set_result = Inspection(
        inspection_id=5,
        sample_id="part-5",
        process_id=1,
        inspected_at=BEFORE_MIDNIGHT,
        status="DEFECT",
        beads=[
            {"bead_no": 1, "status": "DEFECT", "defects": [defect]},
            {"bead_no": 2, "status": "NORMAL", "defects": []},
        ],
    )
    record_repeat_calls(ledger, set_result, [])
    for product in range(6, 11):
        inspect_product(ledger, product)
    assert [(c.inspection_id, c.bead_no, c.defect_code) for c in ledger.new] == [(10, 2, "C01")]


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
        assert bead_observations(inspection, defects) == {1: {"C01"}, 2: {"C01"}}

    recorder = Mock(side_effect=record)
    monkeypatch.setattr(inspections, "record_repeat_calls", recorder)
    sample = WeldSample(sample_id="part-1", image_paths=["one.jpg", "two.jpg"])
    inspections.judge_sample(session, sample, 1, historical=historical)
    assert recorder.call_count == (0 if historical else 1)
    session.commit.assert_called_once()
