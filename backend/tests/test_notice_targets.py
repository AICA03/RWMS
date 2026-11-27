"""공정 지정 공지 (11-27 · 노션 11/27 B안) — 대상별 게시 중 하나 · 보이는 범위 · 옛 API 호환."""

from __future__ import annotations

from conftest import login_as

S = "/api/notices/scoped"


def _post(client, content: str, targets):
    r = client.post(S, json={"content": content, "ends_at": None, "target_process_ids": targets})
    assert r.status_code == 201, r.text
    return r.json()


def test_scoped_notices_replace_only_the_same_audience_and_are_scoped_per_worker(people):
    m, w, o = login_as(people, "manager"), login_as(people, "worker"), login_as(people, "other")
    mine, other = people["p_mine"], people["p_other"]

    assert (
        w.post(S, json={"content": "x", "ends_at": None, "target_process_ids": None}).status_code
        == 403
    )
    assert (
        m.post(S, json={"content": "x", "ends_at": None, "target_process_ids": []}).status_code
        == 422
    )
    assert (
        m.post(
            S, json={"content": "x", "ends_at": None, "target_process_ids": [999999]}
        ).status_code
        == 422
    )
    assert w.get(S).status_code == 403, "게시·이력 목록은 관리자만"

    everyone = _post(m, "전체 공지", None)
    rh = _post(m, "RH 공지", [mine])
    lh = _post(m, "LH 공지", [other])
    assert everyone["target_process_ids"] is None and rh["target_process_ids"] == [mine]
    assert set(everyone["translations"]) == {"en", "id", "th"}

    def active_ids(client):
        return [n["notice_id"] for n in client.get(S + "/current").json()]

    assert active_ids(w) == [rh["notice_id"], everyone["notice_id"]], "담당 공정 + 전체, 최신순"
    assert active_ids(o) == [lh["notice_id"], everyone["notice_id"]]
    assert active_ids(m) == [lh["notice_id"], rh["notice_id"], everyone["notice_id"]], (
        "관리자는 전부"
    )

    # 옛 단건 API 는 보이는 것 중 최신 하나
    assert w.get("/api/notices/current").json()["notice_id"] == rh["notice_id"]
    assert o.get("/api/notices/current").json()["notice_id"] == lh["notice_id"]

    # RH 공지를 다시 올리면 RH 공지만 바뀌고 전체·LH 는 그대로
    rh2 = _post(m, "RH 공지 2", [mine])
    listed = {n["notice_id"]: n for n in m.get(S).json()}
    assert listed[rh["notice_id"]]["closed_at"] is not None
    assert (
        listed[everyone["notice_id"]]["closed_at"] is None
        and listed[lh["notice_id"]]["closed_at"] is None
    )
    assert active_ids(w) == [rh2["notice_id"], everyone["notice_id"]]

    # 전체 공지를 다시 올리면(옛 API) 전체 공지만 바뀐다 — RH·LH 는 그대로
    r = m.post("/api/notices", json={"content": "전체 공지 2", "ends_at": None})
    assert r.status_code == 201, r.text
    assert r.json()["target_process_ids"] is None
    listed = {n["notice_id"]: n for n in m.get("/api/notices").json()}
    assert listed[everyone["notice_id"]]["closed_at"] is not None
    assert (
        listed[rh2["notice_id"]]["closed_at"] is None
        and listed[lh["notice_id"]]["closed_at"] is None
    )
    assert active_ids(w) == [r.json()["notice_id"], rh2["notice_id"]]

    # [RH, LH] 둘 다 지정한 공지는 「공정 지정」으로 남고, 두 공정 작업자 모두에게 보인다
    both = _post(m, "RH·LH 공지", [other, mine])
    assert both["target_process_ids"] == sorted([mine, other])
    assert both["notice_id"] in active_ids(w) and both["notice_id"] in active_ids(o)
    assert m.patch(f"/api/notices/{both['notice_id']}/close").status_code == 200
    assert both["notice_id"] not in active_ids(w)
