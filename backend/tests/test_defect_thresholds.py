"""공정별 결함 임계값 — 조회 범위 · 저장 · 과거 판정 재적용 (11-27, 프론트 요청 노션 11/26 → 11/27)."""

from __future__ import annotations

from conftest import login_as
from sqlalchemy import delete, select

from app.db.models import Inspection, InspectionDefect, ProcessDefectThreshold, Task
from app.db.session import SessionLocal
from app.services import defect_thresholds as dts
from app.services import ml_bridge

PATH = "/api/settings/defect-thresholds/processes"


def _inspection(people, codes: dict[str, float], status: str) -> int:
    """더미 모델은 HOLD 를 내므로 모델 판정·결함 확률·비드를 직접 넣는다 (현장 세트 판정 꼴)."""
    r = login_as(people, "manager").post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    iid = r.json()["inspection_id"]
    people["inspections"].append(iid)
    with SessionLocal() as s:
        i = s.get(Inspection, iid)
        i.status = status
        i.image_missing = False
        over = {c: p >= 0.8 for c, p in codes.items()}
        i.beads = [
            {
                "bead_no": 1,
                "image_no": 0,
                "status": "DEFECT" if any(over.values()) else "NORMAL",
                "image_score": max(codes.values()),
                "defects": [
                    {"defect_code": c, "probability": p, "is_over_threshold": over[c]}
                    for c, p in codes.items()
                ],
            }
        ]
        s.execute(delete(Task).where(Task.inspection_id == iid))
        for c, p in codes.items():
            s.add(
                InspectionDefect(
                    inspection_id=iid, defect_code=c, probability=p, is_over_threshold=over[c]
                )
            )
        s.commit()
    return iid


def _clear(people) -> None:
    with SessionLocal() as s:
        s.execute(
            delete(ProcessDefectThreshold).where(
                ProcessDefectThreshold.process_id.in_([people["p_mine"], people["p_other"]])
            )
        )
        s.commit()


def test_scope_and_defaults(people, monkeypatch):
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.8)
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLDS", {"C08": 0.14, "C09": 0.19})
    _clear(people)
    m, w = login_as(people, "manager"), login_as(people, "worker")

    rows = m.get(PATH).json()["processes"]
    assert [r["process_id"] for r in rows] == sorted(r["process_id"] for r in rows)
    assert len(rows) >= 2, "관리자는 전 공정"
    assert all(
        r["thresholds"] == {"C08": 0.14, "C09": 0.19, "C05": 0.8, "C01": 0.8} for r in rows
    ), "저장된 값이 없으면 서버 설정 — 적힌 코드는 그 값, 나머지는 공통값"
    mine = w.get(PATH).json()["processes"]
    assert [r["process_id"] for r in mine] == [people["p_mine"]], "작업자는 담당 공정만"

    assert (
        w.patch(
            PATH, json={"process_ids": [people["p_mine"]], "thresholds": {"C01": 0.5}}
        ).status_code
        == 403
    )
    assert (
        m.patch(
            PATH, json={"process_ids": [people["p_mine"]], "thresholds": {"C02": 0.5}}
        ).status_code
        == 422
    )
    assert (
        m.patch(
            PATH, json={"process_ids": [people["p_mine"]], "thresholds": {"C01": 1.5}}
        ).status_code
        == 422
    )
    assert (
        m.patch(PATH, json={"process_ids": [999999], "thresholds": {"C01": 0.5}}).status_code == 404
    )
    assert m.patch(PATH, json={"process_ids": [], "thresholds": {"C01": 0.5}}).status_code == 422


def test_patch_saves_only_given_codes_per_process_and_reapplies(people, monkeypatch):
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.8)
    monkeypatch.setattr(
        ml_bridge, "DISPLAY_THRESHOLDS", {"C08": 0.14, "C09": 0.19, "C05": 0.3, "C01": 0.3}
    )
    _clear(people)
    m = login_as(people, "manager")
    mine, other = people["p_mine"], people["p_other"]

    # 기준 0.3 에서 모델이 정상으로 본 기공 0.25 · 결함으로 본 기공 0.45
    low = _inspection(people, {"C01": 0.25, "C09": 0.05}, "NORMAL")
    high = _inspection(people, {"C01": 0.45, "C09": 0.05}, "DEFECT")
    with SessionLocal() as s:
        # 결함 건에 작업자 조치 — 재적용 뒤에도 그대로여야 한다
        pass
    w = login_as(people, "worker")
    r = w.post(f"/api/inspections/{high}/actions", json={"content": "[판정:결함] 재용접"})
    assert r.status_code == 201, r.text

    # 기공 기준을 0.2 로 내린다 — 담당 공정만
    r = m.patch(PATH, json={"process_ids": [mine], "thresholds": {"C01": 0.2}})
    assert r.status_code == 200, r.text
    by_pid = {p["process_id"]: p["thresholds"] for p in r.json()["processes"]}
    assert by_pid[mine] == {"C08": 0.14, "C09": 0.19, "C05": 0.3, "C01": 0.2}, "적은 코드만 바뀜"
    assert by_pid[other]["C01"] == 0.3, "다른 공정은 그대로"
    assert set(by_pid) == {p for p in by_pid}, "응답은 전 공정"

    low_out = m.get(f"/api/inspections/{low}").json()
    assert low_out["status"] == "DEFECT", "0.25 ≥ 0.2 — 과거 모델 판정이 결함으로"
    c01 = next(d for d in low_out["defects"] if d["defect_code"] == "C01")
    assert c01["is_over_threshold"] is True and c01["threshold"] == 0.2
    bead = low_out["beads"][0]
    assert bead["status"] == "DEFECT"
    assert (
        next(d for d in bead["defects"] if d["defect_code"] == "C01")["is_over_threshold"] is True
    )
    with SessionLocal() as s:
        assert s.scalar(select(Task).where(Task.inspection_id == low)) is not None, (
            "결함이 된 판정에 TASK"
        )

    high_out = m.get(f"/api/inspections/{high}").json()
    assert high_out["status"] == "DEFECT" and len(high_out["actions"]) == 1, "조치 기록 보존"

    # 다시 0.5 로 올리면 둘 다 모델 판정은 정상 — 조치·TASK 는 남는다
    r = m.patch(PATH, json={"process_ids": [mine, other], "thresholds": {"C01": 0.5}})
    assert r.status_code == 200, r.text
    assert all(p["thresholds"]["C01"] == 0.5 for p in r.json()["processes"]), "일괄 변경"
    assert m.get(f"/api/inspections/{low}").json()["status"] == "NORMAL"
    high_out = m.get(f"/api/inspections/{high}").json()
    assert high_out["status"] == "NORMAL" and len(high_out["actions"]) == 1
    with SessionLocal() as s:
        assert s.scalar(select(Task).where(Task.inspection_id == low)) is not None, (
            "TASK 는 지우지 않음"
        )
    _clear(people)


def test_new_judgement_uses_process_thresholds(people, monkeypatch):
    """새 판정은 그 공정의 저장값으로 가른다 — 더미 모델 대신 decide 에 들어가는 per_code 를 본다."""
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.8)
    monkeypatch.setattr(
        ml_bridge, "DISPLAY_THRESHOLDS", {"C08": 0.14, "C09": 0.19, "C05": 0.3, "C01": 0.3}
    )
    _clear(people)
    m = login_as(people, "manager")
    assert (
        m.patch(
            PATH, json={"process_ids": [people["p_mine"]], "thresholds": {"C09": 0.22}}
        ).status_code
        == 200
    )
    with SessionLocal() as s:
        assert dts.per_code_for(s, people["p_mine"]) == {
            "C08": 0.14,
            "C09": 0.22,
            "C05": 0.3,
            "C01": 0.3,
        }
        assert dts.per_code_for(s, people["p_other"])["C09"] == 0.19
    _clear(people)
