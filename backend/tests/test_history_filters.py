"""판정 이력 서버 검색 (FR-14 · 11-06, 소민 요청 A2) — GET /api/inspections 의 새 필터.

`final_judge` · `action_status` · `code` (`line_code` 는 11-10 RH/LH 전환으로 삭제). 값의 뜻은 화면(result-model.ts actOf ·
HistoryPage 판정 필터)과 같아야 한다. 더미 모델은 HOLD 만 내므로 정상 자동 건은 status 를 직접 바꾼다.
"""

from __future__ import annotations

import pytest
from conftest import login_as
from sqlalchemy import select

from app.db.models import Inspection, Process
from app.db.session import SessionLocal


def _inspection(people, status: str = "HOLD") -> int:
    r = login_as(people, "manager").post(
        "/api/inspections", json={"sample_id": people["sample_id"], "process_id": people["p_mine"]}
    )
    assert r.status_code == 201, r.text
    iid = r.json()["inspection_id"]
    people["inspections"].append(iid)
    if status != "HOLD":
        with SessionLocal() as s:
            s.get(Inspection, iid).status = status
            s.commit()
    return iid


def _action(client, iid: int, content: str) -> None:
    r = client.post(f"/api/inspections/{iid}/actions", json={"content": content})
    assert r.status_code == 201, r.text


def _ids(client, query: str) -> tuple[set[int], int]:
    r = client.get(f"/api/inspections?limit=200&{query}")
    assert r.status_code == 200, r.text
    return {i["inspection_id"] for i in r.json()}, int(r.headers["X-Total-Count"])


@pytest.fixture()
def five(people):
    """auto(정상·조치 없음) · wait(보류·조치 없음) · done 정상 · done 결함 · more(추가 검사)"""
    w = login_as(people, "worker")
    auto = _inspection(people, "NORMAL")
    wait = _inspection(people, "HOLD")
    ok = _inspection(people, "DEFECT")
    _action(w, ok, "[판정:정상] 재검사 정상")
    ng = _inspection(people, "HOLD")
    _action(w, ng, "[판정:결함] 기공 확인")
    _action(w, ng, "[판정:결함] 노즐 청소")  # 마지막 조치가 기준
    more = _inspection(people, "DEFECT")
    _action(w, more, "[판정:추가 검사 필요] 애매함")
    return w, {"auto": auto, "wait": wait, "ok": ok, "ng": ng, "more": more}


def test_final_judge_follows_last_action_and_auto_normal(five):
    w, f = five
    mine = set(f.values())

    normal, _ = _ids(w, "final_judge=NORMAL")
    defect, _ = _ids(w, "final_judge=DEFECT")
    hold, _ = _ids(w, "final_judge=HOLD")
    none, _ = _ids(w, "final_judge=NONE")

    assert normal & mine == {f["auto"], f["ok"]}, "조치 없는 정상 자동 건도 확정 정상"
    assert defect & mine == {f["ng"]}
    assert hold & mine == {f["more"]}
    assert none & mine == {f["wait"]}, "조치 없는 결함·보류 = 판정 전"


def test_action_status_matches_screen_rule(five):
    w, f = five
    mine = set(f.values())

    assert _ids(w, "action_status=auto")[0] & mine == {f["auto"]}
    assert _ids(w, "action_status=wait")[0] & mine == {f["wait"]}
    assert _ids(w, "action_status=more")[0] & mine == {f["more"]}
    assert _ids(w, "action_status=done")[0] & mine == {f["ok"], f["ng"]}


def test_filters_combine_and_total_header_counts_filtered_rows(five):
    w, f = five
    ids, total = _ids(w, "final_judge=DEFECT&action_status=done&status=HOLD")
    assert f["ng"] in ids and f["more"] not in ids
    assert total == len(ids) or total > 200


def test_code_matches_digits_only(five):
    w, f = five
    iid = f["ng"]
    for q in (f"W-{iid}", f"w-{iid}", str(iid), str(iid)[-2:]):
        ids, _ = _ids(w, f"code={q}")
        assert iid in ids, q
    assert _ids(w, "code=W-")[0] & set(f.values()) == set(f.values()), "숫자 없으면 필터 없음"
    assert _ids(w, "code=abc")[0] == set(), "숫자가 아닌 검색어는 0건"


def test_ids_returns_exactly_those_inspections_in_one_call(five):
    """11-12 소민 요청 — 작업 목록 화면이 판정 상세를 한 건씩 부르던 것을 한 번에."""
    w, f = five
    r = w.get(f"/api/inspections?ids={f['ng']},{f['more']},{f['auto']}&limit=1")
    assert r.status_code == 200, r.text
    got = {i["inspection_id"]: i for i in r.json()}
    assert set(got) == {f["ng"], f["more"], f["auto"]}, "limit 에 잘리지 않는다"
    assert len(got[f["ng"]]["actions"]) == 2, "상세와 같은 내용(조치 포함)"
    assert got[f["ng"]] == w.get(f"/api/inspections/{f['ng']}").json()


def test_ids_drops_missing_and_out_of_scope_without_error(people):
    iid = _inspection(people)
    mine = login_as(people, "worker").get(f"/api/inspections?ids={iid},999999999999")
    assert [i["inspection_id"] for i in mine.json()] == [iid], "없는 id 는 빠진다"
    other = login_as(people, "other").get(f"/api/inspections?ids={iid}")
    assert other.status_code == 200 and other.json() == [], "담당 공정 밖은 오류 없이 빠진다"


def test_ids_rejects_more_than_200_and_malformed(people):
    w = login_as(people, "worker")
    assert w.get("/api/inspections?ids=" + ",".join(map(str, range(1, 201)))).status_code == 200
    assert w.get("/api/inspections?ids=" + ",".join(map(str, range(1, 202)))).status_code == 422
    for bad in ("", "1,,2", "abc", "1;2"):
        assert w.get(f"/api/inspections?ids={bad}").status_code == 422, bad


def test_line_code_filter_is_gone_and_process_id_is_the_side(people):
    """11-10 소민 14절 R7 — `line_code` 삭제, 공정(RH·LH) 필터는 `process_id`."""
    w = login_as(people, "worker")
    iid = _inspection(people)

    assert iid in _ids(w, f"process_id={people['p_mine']}")[0]
    assert iid not in _ids(w, f"process_id={people['p_other']}")[0]
    with SessionLocal() as s:
        code = s.scalar(select(Process.code).where(Process.process_id == people["p_mine"]))
    assert all(i["side"] == code for i in w.get("/api/inspections?limit=50").json())
    # 모르는 쿼리 파라미터는 무시된다 — line_code 를 보내도 거르지 않는다
    assert iid in _ids(w, "line_code=B")[0]
