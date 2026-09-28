"""접근 제어와 TASK 규칙 — FR-22 · NFR-13 · 설계서 3.5 · 5장.

담당 작업자 · 타공정 작업자 · 관리자 셋으로 같은 요청을 보내 응답이 갈리는지 본다.
판정은 더미(HOLD)로 만들어지므로 TASK 가 함께 생긴다. 만든 행은 끝에 지운다.
"""

from __future__ import annotations

import secrets

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.models import (
    ActionRecord,
    AppUser,
    Inspection,
    InspectionDefect,
    Knowhow,
    Process,
    SupervisorCall,
    Task,
    UserSession,
    WeldSample,
)
from app.db.session import SessionLocal
from app.main import create_app


@pytest.fixture()
def people():
    """담당 작업자(공정 0) · 타공정 작업자(공정 3) · 관리자. 끝나면 만든 행 전부 삭제."""
    pw = secrets.token_urlsafe(9)
    pw_hash = bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()
    with SessionLocal() as s:
        procs = list(s.scalars(select(Process.process_id).order_by(Process.process_id)))
        assert len(procs) >= 4, "시드가 없다. scripts/seed.py 를 먼저 돌린다"
        users = {
            "worker": AppUser(
                login_id="ta_w_" + secrets.token_hex(3),
                password_hash=pw_hash,
                name="담당",
                role="WORKER",
                process_ids=[procs[0]],
            ),
            "other": AppUser(
                login_id="ta_o_" + secrets.token_hex(3),
                password_hash=pw_hash,
                name="타공정",
                role="WORKER",
                process_ids=[procs[3]],
            ),
            "manager": AppUser(
                login_id="ta_m_" + secrets.token_hex(3),
                password_hash=pw_hash,
                name="관리자",
                role="MANAGER",
                process_ids=[],
            ),
        }
        s.add_all(users.values())
        s.commit()
        sample_id = s.scalar(select(WeldSample.sample_id).order_by(WeldSample.sample_id).limit(1))
        ctx = {
            "pw": pw,
            "ids": {k: u.user_id for k, u in users.items()},
            "logins": {k: u.login_id for k, u in users.items()},
            "p_mine": procs[0],
            "p_other": procs[3],
            "sample_id": sample_id,
            "inspections": [],
        }
    yield ctx
    with SessionLocal() as s:
        uids = list(ctx["ids"].values())
        iids = ctx["inspections"]
        s.execute(delete(SupervisorCall).where(SupervisorCall.requested_by.in_(uids)))
        s.execute(delete(Knowhow).where(Knowhow.author_id.in_(uids)))
        s.execute(delete(ActionRecord).where(ActionRecord.inspection_id.in_(iids)))
        s.execute(delete(Task).where(Task.inspection_id.in_(iids)))
        s.execute(delete(InspectionDefect).where(InspectionDefect.inspection_id.in_(iids)))
        s.execute(delete(Inspection).where(Inspection.inspection_id.in_(iids)))
        s.execute(delete(UserSession).where(UserSession.user_id.in_(uids)))
        s.execute(delete(AppUser).where(AppUser.user_id.in_(uids)))
        s.commit()


def _client(people, who: str) -> TestClient:
    c = TestClient(create_app())
    r = c.post(
        "/api/auth/login", json={"login_id": people["logins"][who], "password": people["pw"]}
    )
    assert r.status_code == 200, r.text
    return c


def _make_inspection(people, client) -> dict:
    r = client.post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    body = r.json()
    people["inspections"].append(body["inspection_id"])
    return body


def test_worker_cannot_create_inspection_outside_own_process(people):
    w = _client(people, "worker")
    r = w.post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_other"]}
    )
    assert r.status_code == 403
    assert "담당 공정 밖" in r.json()["detail"]
    assert str(people["ids"]["worker"]) not in r.json()["detail"], "응답에 ID 를 노출하지 않는다"


def test_other_worker_gets_404_manager_gets_200(people):
    insp = _make_inspection(people, _client(people, "worker"))
    url = f"/api/inspections/{insp['inspection_id']}"
    assert _client(people, "other").get(url).status_code == 404
    assert _client(people, "manager").get(url).status_code == 200


def test_task_list_is_scoped_to_own_process(people):
    insp = _make_inspection(people, _client(people, "worker"))
    tid = insp["inspection_id"]
    mine = [
        t for t in _client(people, "worker").get("/api/tasks").json() if t["inspection_id"] == tid
    ]
    theirs = [
        t for t in _client(people, "other").get("/api/tasks").json() if t["inspection_id"] == tid
    ]
    assert len(mine) == 1 and mine[0]["status"] == "NEW"
    assert theirs == []


def test_task_cannot_be_completed_before_acknowledged(people):
    w = _client(people, "worker")
    insp = _make_inspection(people, w)
    task = next(
        t for t in w.get("/api/tasks").json() if t["inspection_id"] == insp["inspection_id"]
    )
    r = w.patch(f"/api/tasks/{task['task_id']}/complete")
    assert r.status_code == 409
    r = w.patch(f"/api/tasks/{task['task_id']}/acknowledge")
    assert r.json()["status"] == "ACKNOWLEDGED" and r.json()["ack_source"] == "EXPLICIT"
    r = w.patch(f"/api/tasks/{task['task_id']}/complete")
    assert r.status_code == 200 and r.json()["completed_at"] is not None


def test_saving_action_acknowledges_task(people):
    w = _client(people, "worker")
    insp = _make_inspection(people, w)
    r = w.post(f"/api/inspections/{insp['inspection_id']}/actions", json={"content": "재용접"})
    assert r.status_code == 201
    task = next(
        t for t in w.get("/api/tasks").json() if t["inspection_id"] == insp["inspection_id"]
    )
    assert task["status"] == "ACKNOWLEDGED" and task["ack_source"] == "ACTION_SAVED"


def test_other_worker_cannot_write_severity_or_action(people):
    insp = _make_inspection(people, _client(people, "worker"))
    o = _client(people, "other")
    iid = insp["inspection_id"]
    assert (
        o.patch(f"/api/inspections/{iid}/severity", json={"severity_grade": "REPAIR"}).status_code
        == 403
    )
    assert o.post(f"/api/inspections/{iid}/actions", json={"content": "x"}).status_code == 403


def test_only_manager_marks_call_seen_and_calls_are_scoped(people):
    w = _client(people, "worker")
    r = w.post("/api/calls", json={"process_id": people["p_mine"]})
    assert r.status_code == 201
    call_id = r.json()["call_id"]
    assert w.patch(f"/api/calls/{call_id}/seen").status_code == 403
    assert all(c["call_id"] != call_id for c in _client(people, "other").get("/api/calls").json())
    assert (
        _client(people, "manager").patch(f"/api/calls/{call_id}/seen").json()["seen_at"] is not None
    )


def test_knowhow_rejects_unknown_defect_code(people):
    w = _client(people, "worker")
    assert w.post("/api/knowhow", json={"content": "x", "defect_codes": ["C10"]}).status_code == 422
    assert w.post("/api/knowhow", json={"content": "x", "defect_codes": ["C09"]}).status_code == 201


def test_sample_image_is_served_as_jpeg(people, monkeypatch):
    """FR-04 근거 사진 — 로그인한 사람에게 파일 그대로. 없는 순번은 404, 쿠키 없으면 401."""
    from pathlib import Path

    from app.api import samples as samples_api

    root = (
        Path(__file__).resolve().parents[2] / "intel_weld_full/raid/intel_robotic_welding_dataset"
    )
    if not root.is_dir():
        pytest.skip("Intel 원본 폴더가 없다")
    monkeypatch.setattr(samples_api, "WELD_DATA_ROOT", str(root))

    w = _client(people, "worker")
    insp = _make_inspection(people, w)
    assert insp["image_urls"] and insp["image_urls"][0].endswith("/images/0")
    r = w.get(insp["image_urls"][0])
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert r.content[:2] == b"\xff\xd8", "JPEG 매직 바이트"
    assert w.get(f"/api/samples/{people['sample_id']}/images/99").status_code == 404
    assert TestClient(create_app()).get(insp["image_urls"][0]).status_code == 401
