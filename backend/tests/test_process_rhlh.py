"""공정 RH / LH 전환 (11-10, 소민 14절 R1~R9).

공정은 2행(1 = RH · 2 = LH). 판정의 공정은 부품 side 로 서버가 정하고(`process_id` 무시), 표에 없는
현장 부품은 422. 응답에 `side`. 작업자는 담당 하나. 통계는 `by_process[].code` 와 `by_bead`.
"""

from __future__ import annotations

from conftest import login_as
from sqlalchemy import delete, select

from app.db.models import Inspection, InspectionDefect, Process, Task, WeldSample
from app.db.session import SessionLocal
from app.services import part_side

FIELD_ROOT = "field/"


def _field_sample(side: str) -> str | None:
    """DB 에 있는 현장 샘플 중 그 side 인 것 하나 (없으면 None → 그 테스트는 건너뜀)."""
    with SessionLocal() as s:
        for sid in s.scalars(
            select(WeldSample.sample_id).where(WeldSample.sample_id.like(FIELD_ROOT + "%"))
        ):
            if part_side.side_of(sid) == side:
                return sid
    return None


def _cleanup(iid: int) -> None:
    with SessionLocal() as s:
        s.execute(delete(Task).where(Task.inspection_id == iid))
        s.execute(delete(InspectionDefect).where(InspectionDefect.inspection_id == iid))
        s.execute(delete(Inspection).where(Inspection.inspection_id == iid))
        s.commit()


def test_processes_are_rh_and_lh_with_fixed_ids(people):
    with SessionLocal() as s:
        rows = s.execute(
            select(Process.process_id, Process.code).order_by(Process.process_id)
        ).all()
    assert rows == [(1, "RH"), (2, "LH")]


def test_side_table_covers_demo_parts_and_rejects_unknown():
    assert part_side.side_of("field/iphone5-11") == "RH"
    assert part_side.side_of("field/galaxy5-81") == "LH"
    assert part_side.side_of("field/galaxy5-5+6") == "LH"  # 소민이 미분류라 본 3건도 v8 표엔 있다
    assert part_side.side_of("field/no-such-part") is None
    assert part_side.side_of("10_crater_cracks_7_03-20-23_Fe410/04-03-23-0010-11") is None  # Intel


def test_create_uses_part_side_and_ignores_given_process(people):
    """R2·R3 — 현장 샘플은 서버가 side 로 공정을 정한다. 응답 `side` = 공정 code."""
    sid = _field_sample("RH")
    if sid is None:
        return  # 로컬 DB 에 현장 샘플이 없으면 볼 수 없다
    m = login_as(people, "manager")
    r = m.post("/api/inspections", json={"sample_id": sid, "process_id": 2})  # LH 라고 보내도
    assert r.status_code == 201, r.text
    out = r.json()
    try:
        assert out["process_id"] == 1 and out["side"] == "RH"
        assert m.post("/api/inspections", json={"sample_id": sid}).status_code == 201
        people["inspections"].append(m.get("/api/inspections?limit=1").json()[0]["inspection_id"])
    finally:
        _cleanup(out["inspection_id"])


def test_worker_cannot_judge_the_other_side(people):
    """작업자는 판정을 만들 수 없다 — 생성은 시연 환경의 관리자만(11-10, PR 154). 반대쪽 부품도 403."""
    sid = _field_sample("LH")
    if sid is None:
        return
    w = login_as(people, "worker")
    assert w.post("/api/inspections", json={"sample_id": sid}).status_code == 403


def test_unknown_field_part_is_422_and_intel_needs_process_id(people):
    m = login_as(people, "manager")
    with SessionLocal() as s:
        s.add(WeldSample(sample_id="field/zz-test-part", batch_id="zz", image_paths=[]))
        s.commit()
    try:
        r = m.post("/api/inspections", json={"sample_id": "field/zz-test-part"})
        assert r.status_code == 422 and "부품표" in r.json()["detail"]
    finally:
        with SessionLocal() as s:
            s.execute(delete(WeldSample).where(WeldSample.sample_id == "field/zz-test-part"))
            s.commit()
    # Intel 샘플(side 없음)은 process_id 가 있어야 한다
    r = m.post("/api/inspections", json={"sample_id": people["sample_id"]})
    assert r.status_code == 422


def test_inspection_out_carries_side_everywhere(people):
    w = login_as(people, "worker")
    r = login_as(people, "manager").post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    iid = r.json()["inspection_id"]
    people["inspections"].append(iid)
    assert r.json()["side"] == "RH"
    assert w.get(f"/api/inspections/{iid}").json()["side"] == "RH"
    assert all(i["side"] in ("RH", "LH") for i in w.get("/api/inspections?limit=20").json())


def test_new_worker_needs_exactly_one_process(people):
    m = login_as(people, "manager")
    body = {"login_id": "20249997", "name": "두 공정", "password": "pw1234", "process_ids": [1, 2]}
    assert m.post("/api/users", json=body).status_code == 422
    assert m.post("/api/users", json={**body, "process_ids": []}).status_code == 422


def test_stats_by_process_code_and_by_bead(people):
    """R6 — by_process 에 code, by_bead 는 세트 판정의 비드별 모델 판정."""
    sid = _field_sample("RH")
    m = login_as(people, "manager")
    created = None
    if sid is not None:
        r = m.post("/api/inspections", json={"sample_id": sid})
        assert r.status_code == 201, r.text
        created = r.json()["inspection_id"]
    try:
        out = m.get("/api/stats?process_id=1").json()
        assert all(p["code"] == "RH" for p in out["by_process"])
        if created is not None:
            beads = [b for b in out["by_bead"] if b["process_id"] == 1]
            assert {b["bead_no"] for b in beads} >= {1, 2, 3, 4, 5}
            assert all(b["normal"] + b["defect"] + b["hold"] >= 1 for b in beads)
        assert m.get("/api/stats?line_code=A").status_code == 200, "모르는 파라미터는 무시"
    finally:
        if created is not None:
            _cleanup(created)
