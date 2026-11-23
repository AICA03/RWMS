"""DB·날짜가 담을 수 없는 값 (11-23, 11-20 백엔드 점검 L1·L2).

bigint 를 넘는 숫자 · NUL 문자가 든 글 · 달력 끝 날짜는 입력 검사를 지나 DB·날짜 계산에서 터져 500 이었다.
경로마다 막지 않고 앱 한 곳(main.py 예외 처리)에서 422 로 답한다.
"""

from __future__ import annotations

import pytest
from conftest import login_as

BIG = 10**30  # bigint(약 9.2 × 10^18) 밖


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", f"/api/inspections/{BIG}", None),
        ("GET", f"/api/inspections?since_id={BIG}", None),
        ("GET", f"/api/inspections?process_id={BIG}", None),
        ("GET", f"/api/inspections/{BIG}/similar", None),
        ("GET", f"/api/reports/{BIG}", None),
        ("PATCH", f"/api/users/{BIG}", {"language": "ko"}),
        ("PATCH", f"/api/tasks/{BIG}/acknowledge", None),
        ("PATCH", f"/api/calls/{BIG}/seen", None),
        ("DELETE", f"/api/shifts/{BIG}", None),
        ("POST", "/api/calls", {"process_id": BIG}),
    ],
)
def test_number_beyond_bigint_is_422(people, method, path, body):
    r = login_as(people, "manager").request(method, path, json=body)
    assert r.status_code == 422, r.text


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/notices", {"content": "a\x00b"}),
        ("/api/knowhow", {"title": "t", "content": "a\x00b"}),
        ("/api/knowhow", {"title": "가" * 201, "content": "칸(200자)보다 긴 제목"}),
    ],
)
def test_text_the_db_cannot_hold_is_422(people, path, body):
    r = login_as(people, "manager").post(path, json=body)
    assert r.status_code == 422, r.text


@pytest.mark.parametrize(
    "body",
    [
        {"date": "9999-12-31", "start": "22:00", "end": "06:00", "overnight": True, "task": "t"},
        {"date": "0001-01-01", "start": "08:00", "end": "17:00", "task": "t"},
    ],
)
def test_shift_on_calendar_edge_is_422(people, body):
    r = login_as(people, "manager").post(
        "/api/shifts", json={"user_id": people["ids"]["worker"], **body}
    )
    assert r.status_code == 422, r.text


@pytest.mark.parametrize("body", [{"period_from": "9999-12-31"}, {"period_to": "0001-01-01"}])
def test_handover_on_calendar_edge_is_422(people, body):
    r = login_as(people, "worker").post("/api/reports/handover", json=body)
    assert r.status_code == 422, r.text
