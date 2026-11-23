"""보고서 인수인계 제거 (11-23 팀 회의) — 작업자 로그인 팝업(근무 시작 전 확인)과 헷갈려 없앴다.

만드는 API 는 없고, 예전에 만든 HANDOVER 행은 DB 에 남지만 목록·상세에서 보이지 않는다.
보고서는 이제 관리자만 본다(작업자가 볼 수 있던 것이 인수인계뿐이었다).
"""

from __future__ import annotations

from conftest import login_as

from app.db.models import Report
from app.db.session import SessionLocal


def test_handover_report_cannot_be_created(people):
    m = login_as(people, "manager")
    assert m.post("/api/reports/handover").status_code in (404, 405)
    assert login_as(people, "worker").post("/api/reports/handover").status_code in (404, 405)


def test_old_handover_rows_are_hidden(people):
    with SessionLocal() as s:
        old = Report(
            report_type="HANDOVER",
            process_id=people["p_mine"],
            draft_content="예전 인수인계",
            sections=[],
            citations=[],
            params={},
        )
        s.add(old)
        s.commit()
        rid = old.report_id
    people["reports"].append(rid)
    m = login_as(people, "manager")

    assert rid not in {r["report_id"] for r in m.get("/api/reports").json()}
    assert m.get(f"/api/reports/{rid}").status_code == 404
    assert m.patch(f"/api/reports/{rid}", json={"draft_content": "고침"}).status_code == 404
    assert m.delete(f"/api/reports/{rid}").status_code == 404


def test_workers_have_no_report_access(people):
    w = login_as(people, "worker")
    assert w.get("/api/reports").status_code == 403
