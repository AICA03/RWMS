"""접근 제어와 TASK 규칙 — FR-22 · NFR-13 · 설계서 3.5 · 5장.

담당 작업자 · 타공정 작업자 · 관리자 셋으로 같은 요청을 보내 응답이 갈리는지 본다.
판정은 더미(HOLD)로 만들어지므로 TASK 가 함께 생긴다. 만든 행은 끝에 지운다.
"""

from __future__ import annotations

import pytest
from conftest import login_as as _client  # 공용 픽스처·헬퍼는 conftest.py 에 있다
from fastapi.testclient import TestClient

from app.main import create_app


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


def test_call_complete_requires_manager_and_seen_first(people):
    """호출 완료 (10-13): 작업자 403 · 확인 전 409 · 확인 뒤 200 · 다시 눌러도 같은 시각."""
    w = _client(people, "worker")
    m = _client(people, "manager")
    call_id = w.post("/api/calls", json={"process_id": people["p_mine"]}).json()["call_id"]
    assert w.patch(f"/api/calls/{call_id}/complete").status_code == 403
    assert m.patch(f"/api/calls/{call_id}/complete").status_code == 409
    m.patch(f"/api/calls/{call_id}/seen")
    done = m.patch(f"/api/calls/{call_id}/complete").json()
    assert done["completed_at"] is not None and done["completed_by"] == people["ids"]["manager"]
    assert m.patch(f"/api/calls/{call_id}/complete").json()["completed_at"] == done["completed_at"]
    assert m.patch("/api/calls/999999/complete").status_code == 404


def test_knowhow_rejects_unknown_defect_code(people):
    w = _client(people, "worker")
    # C10·C11 은 10-30 부터 코드표에 있다 — 표 밖은 C12
    assert w.post("/api/knowhow", json={"content": "x", "defect_codes": ["C12"]}).status_code == 422
    assert w.post("/api/knowhow", json={"content": "x", "defect_codes": ["C11"]}).status_code == 201


def test_sample_image_is_served_as_jpeg(people, monkeypatch):
    """FR-04 근거 사진 — 로그인한 사람에게 파일 그대로. 없는 순번은 404, 쿠키 없으면 401."""
    from pathlib import Path

    from app import config

    root = (
        Path(__file__).resolve().parents[2] / "intel_weld_full/raid/intel_robotic_welding_dataset"
    )
    if not root.is_dir():
        pytest.skip("Intel 원본 폴더가 없다")
    monkeypatch.setattr(config, "WELD_DATA_ROOT", str(root))

    w = _client(people, "worker")
    insp = _make_inspection(people, w)
    assert insp["image_urls"] and insp["image_urls"][0].endswith("/images/0")
    r = w.get(insp["image_urls"][0])
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert r.content[:2] == b"\xff\xd8", "JPEG 매직 바이트"
    assert w.get(f"/api/samples/{people['sample_id']}/images/99").status_code == 404
    assert TestClient(create_app()).get(insp["image_urls"][0]).status_code == 401


def test_post_inspection_judges_whole_set(people):
    """POST /api/inspections 는 샘플 사진 전부를 세트로 판정한다 (10-28 결정, API_REQUESTS.md 11절)."""
    w = _client(people, "worker")
    body = _make_inspection(people, w)
    n = len(body["image_urls"])
    assert n >= 1 and body["image_no"] is None
    assert [b["bead_no"] for b in body["beads"]] == list(range(1, n + 1))
    assert [b["image_url"] for b in body["beads"]] == body["image_urls"]
    statuses = [b["status"] for b in body["beads"]]
    expect = "DEFECT" if "DEFECT" in statuses else ("HOLD" if "HOLD" in statuses else "NORMAL")
    assert body["status"] == expect, (
        "세트 판정 = 하나라도 DEFECT → DEFECT, 아니면 HOLD, 아니면 NORMAL"
    )
    scores = [b["image_score"] for b in body["beads"] if b["image_score"] is not None]
    if scores:
        assert body["image_score"] == pytest.approx(max(scores), abs=1e-4)
    # 세트의 결함 확률 = 코드별 비드 최대
    for d in body["defects"]:
        per_bead = [
            x["probability"]
            for b in body["beads"]
            for x in b["defects"]
            if x["defect_code"] == d["defect_code"]
        ]
        assert d["probability"] == pytest.approx(max(per_bead), abs=1e-4)
    # image_no 를 보내도 세트 판정 (옛 「시연 ▾」 호환)
    r = w.post(
        "/api/inspections",
        json={"sample_id": people["sample_id"], "process_id": people["p_mine"], "image_no": 3},
    )
    assert r.status_code == 201, r.text
    people["inspections"].append(r.json()["inspection_id"])
    assert r.json()["image_no"] is None and len(r.json()["beads"]) == n


def test_sample_list_follows_model_chain(people, monkeypatch):
    """GET /api/samples 는 현재 모델 계열(MODEL_CHAIN)의 샘플만 — 프론트가 첫 항목 접두사로 시연 목록을 고른다 (10-30)."""
    from app.services import ml_bridge

    w = _client(people, "worker")
    monkeypatch.setattr(ml_bridge, "MODEL_CHAIN", "intel")
    ids = [s["sample_id"] for s in w.get("/api/samples?limit=200").json()]
    assert ids and not any(i.startswith("field/") for i in ids)
    monkeypatch.setattr(ml_bridge, "MODEL_CHAIN", "field")
    ids = [s["sample_id"] for s in w.get("/api/samples?limit=200").json()]
    assert all(i.startswith("field/") for i in ids)
