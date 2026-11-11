"""스트림 시뮬레이션(FR-05) — 짧은 간격으로 3건만 돌려 본다. 만든 판정은 끝에 지운다."""

from __future__ import annotations

import time

import pytest
from conftest import login_as as _client
from sqlalchemy import delete, func, select

from app.db.models import ActionRecord, Inspection, InspectionDefect, Task
from app.db.session import SessionLocal
from app.services import stream as stream_service


@pytest.fixture()
def fresh_runner(monkeypatch):
    r = stream_service.StreamRunner()
    monkeypatch.setattr(stream_service, "runner", r)
    from app.api import stream as stream_api

    monkeypatch.setattr(stream_api, "runner", r)
    yield r
    r.stop()
    ids = r.status.created_ids
    with SessionLocal() as s:
        s.execute(delete(ActionRecord).where(ActionRecord.inspection_id.in_(ids)))
        s.execute(delete(Task).where(Task.inspection_id.in_(ids)))
        s.execute(delete(InspectionDefect).where(InspectionDefect.inspection_id.in_(ids)))
        s.execute(delete(Inspection).where(Inspection.inspection_id.in_(ids)))
        s.commit()


def _wait_done(client, timeout=10.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = client.get("/api/stream/status").json()
        if not st["running"]:
            return st
        time.sleep(0.05)
    raise AssertionError("스트림이 제때 끝나지 않았다")


def test_worker_cannot_use_stream_even_in_demo_mode(people, fresh_runner):
    """시연 환경이어도 작업자는 조작·상태 조회를 할 수 없다. 비로그인은 401이다."""
    w = _client(people, "worker")
    assert w.post("/api/stream/start", json={"interval_sec": 30}).status_code == 403
    assert w.post("/api/stream/stop").status_code == 403
    assert w.get("/api/stream/status").status_code == 403
    assert fresh_runner.status.running is False
    from fastapi.testclient import TestClient

    from app.main import create_app

    assert TestClient(create_app()).post("/api/stream/start", json={}).status_code == 401


def test_stream_judges_limit_then_stops_and_polling_returns_new_ones(people, fresh_runner):
    m = _client(people, "manager")
    # 시연 판정은 inspected_at 이 무작위라 "가장 최근"이 가장 큰 id 가 아니다. id 최댓값을 기준으로 잡는다
    with SessionLocal() as s:
        since = s.scalar(select(func.max(Inspection.inspection_id))) or 0

    r = m.post("/api/stream/start", json={"interval_sec": 0.05, "limit": 3})
    assert r.status_code == 201 or r.status_code == 200
    assert r.json()["running"] is True
    assert m.post("/api/stream/start", json={"interval_sec": 1}).status_code == 409

    st = _wait_done(m)
    assert st["judged"] == 3 and st["error"] is None
    assert st["last_inspection_id"] is not None

    new = m.get(f"/api/inspections?since_id={since}").json()
    ids = [i["inspection_id"] for i in new]
    assert ids == sorted(ids), "폴링은 오래된 순"
    assert set(fresh_runner.status.created_ids) <= set(ids)
    # Intel 체인: 판정 단위 사진 1장 — 근거 사진도 그 1장, 순번이 함께 온다.
    # 현장 체인(MODEL_CHAIN=field): 제품 1개 = 비드 세트 — 사진 전부와 beads 가 온다 (10-28)
    from app.services import ml_bridge

    if ml_bridge.MODEL_CHAIN == "field":
        assert all(i["image_no"] is None and len(i["beads"]) == len(i["image_urls"]) for i in new)
        assert all(i["beads"][0]["image_url"] == i["image_urls"][0] for i in new)
    else:
        assert all(len(i["image_urls"]) == 1 for i in new if i["sample_id"])
        assert all(i["image_urls"][0].endswith(f"/images/{i['image_no']}") for i in new)
    # 다음 폴링은 마지막 id 뒤만
    assert m.get(f"/api/inspections?since_id={st['last_inspection_id']}").json() == []


def test_stream_can_be_limited_to_given_processes(people, fresh_runner):
    m = _client(people, "manager")
    m.post(
        "/api/stream/start",
        json={"interval_sec": 0.05, "limit": 4, "process_ids": [people["p_other"]]},
    )
    _wait_done(m)
    with SessionLocal() as s:
        procs = set(
            s.scalars(
                select(Inspection.process_id).where(
                    Inspection.inspection_id.in_(fresh_runner.status.created_ids)
                )
            )
        )
    assert procs == {people["p_other"]}


def test_stop_ends_a_running_stream(people, fresh_runner):
    m = _client(people, "manager")
    m.post("/api/stream/start", json={"interval_sec": 30})
    time.sleep(0.2)
    st = m.post("/api/stream/stop").json()
    assert st["running"] is False and st["judged"] >= 1


def test_demo_order_mixes_a_good_every_third():
    from app.services.stream import demo_order

    rows = [(f"g{i}", "Good") for i in range(10)] + [(f"b{i}", "Porosity") for i in range(20)]
    order = demo_order(rows)
    assert sorted(order) == sorted(sid for sid, _ in rows), "빠지거나 겹치는 샘플이 없다"
    kinds = ["G" if s.startswith("g") else "B" for s in order[:15]]
    assert kinds == ["B", "B", "G"] * 5
