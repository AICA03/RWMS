"""유사 사례·과거 조치 검색 (FR-09, 11-03) — GET /api/inspections/{id}/similar.

현장 지식은 임베딩 코사인 유사도(conftest 가짜 임베딩: 같은 낱말이 많을수록 가깝다), 과거 조치는
같은 결함 코드를 가진 다른 판정의 조치 기록이다. LLM 은 부르지 않는다.
"""

from __future__ import annotations

import pytest
from conftest import login_as

from app.db.models import InspectionDefect, Knowhow
from app.db.session import SessionLocal
from app.services import embeddings


def _inspection(people, client, defect_codes: list[str], process_id: int | None = None) -> int:
    """더미 모델은 HOLD 뿐이라 기준 초과 결함을 직접 넣는다."""
    r = client.post(
        "/api/inspections",
        json={"sample_id": people["sample_id"], "process_id": process_id or people["p_mine"]},
    )
    assert r.status_code == 201, r.text
    iid = r.json()["inspection_id"]
    people["inspections"].append(iid)
    with SessionLocal() as s:
        for code in defect_codes:
            s.add(
                InspectionDefect(
                    inspection_id=iid, defect_code=code, probability=0.9, is_over_threshold=True
                )
            )
        s.commit()
    return iid


def _knowhow(client, title: str, content: str, codes: list[str], caution: str | None = None):
    r = client.post(
        "/api/knowhow",
        json={
            "title": title,
            "content": content,
            "defect_codes": codes,
            "conditions": {"caution": caution} if caution else None,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["knowhow_id"]


def test_knowhow_gets_embedding_on_create_and_update(people):
    m = login_as(people, "manager")
    kid = _knowhow(m, "기공 대응", "노즐 청소 후 재용접", ["C01"])

    with SessionLocal() as s:
        k = s.get(Knowhow, kid)
        assert k.embedding is not None and len(k.embedding) == 768
        before = list(k.embedding)

    r = m.patch(
        f"/api/knowhow/{kid}",
        json={"title": "기공 대응", "content": "가스 유량 상향 후 재용접", "defect_codes": ["C01"]},
    )
    assert r.status_code == 200, r.text
    with SessionLocal() as s:
        assert list(s.get(Knowhow, kid).embedding) != before


def test_similar_ranks_knowhow_by_text_similarity(people):
    m = login_as(people, "manager")
    _knowhow(m, "크레이터 크랙 끝단 처리", "크랙은 끝단 되돌리기 용접으로 메운다", ["C09"])
    close = _knowhow(
        m, "기공 노즐 청소", "기공 발생 시 노즐 청소 뒤 재용접", ["C01"], "용접 전 노즐 확인"
    )
    far = _knowhow(m, "지그 점검", "지그 재고정과 루트 갭 재측정", ["C01"])
    w = login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])
    w.post(f"/api/inspections/{iid}/actions", json={"content": "[판정:결함] 기공 확인, 노즐 청소"})

    r = w.get(f"/api/inspections/{iid}/similar")

    assert r.status_code == 200, r.text
    out = r.json()
    assert out["defect_codes"] == ["C01"]
    ids = [k["knowhow_id"] for k in out["knowhow"]]
    assert ids[0] == close, "결함 코드가 같고 글이 비슷한 것이 1등"
    assert far in ids and ids.index(far) > ids.index(close)
    assert all(0.0 <= k["similarity"] <= 1.0 for k in out["knowhow"])
    assert out["knowhow"][0]["caution"] == "용접 전 노즐 확인"
    assert out["recommendation"] == "기공 발생 시 노즐 청소 뒤 재용접"


def test_similar_prefers_same_defect_code_then_fills_from_others(people):
    m = login_as(people, "manager")
    other_code = _knowhow(m, "크랙 끝단", "끝단 되돌리기 용접", ["C09"])
    same_code = _knowhow(m, "지그 재고정", "루트 갭 재측정", ["C01"])
    w = login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])

    out = w.get(f"/api/inspections/{iid}/similar").json()

    ids = [k["knowhow_id"] for k in out["knowhow"]]
    assert ids[0] == same_code, "결함 코드 1차 필터가 먼저"
    assert other_code in ids, "모자라면 다른 코드 글로 채운다"


def test_similar_lists_past_actions_of_same_defect_with_effectiveness(people):
    w = login_as(people, "worker")
    old = _inspection(people, w, ["C01"])
    w.post(
        f"/api/inspections/{old}/actions",
        json={"content": "[판정:결함] 노즐 청소", "result_status": "NORMAL"},
    )
    unrelated = _inspection(people, w, ["C09"])
    w.post(f"/api/inspections/{unrelated}/actions", json={"content": "[판정:결함] 끝단 메움"})
    now = _inspection(people, w, ["C01"])
    w.post(f"/api/inspections/{now}/actions", json={"content": "[판정:결함] 이번 건 메모"})

    out = w.get(f"/api/inspections/{now}/similar").json()

    acts = out["actions"]
    ids = [a["inspection_id"] for a in acts]
    # 로컬 DB 의 시연 데이터(같은 결함의 옛 조치)가 뒤에 더 붙을 수 있다 — 최신순이라 방금 것이 1등
    assert ids[0] == old, "같은 결함의 다른 판정, 최신순"
    assert now not in ids, "자기 자신은 제외"
    assert unrelated not in ids, "다른 결함은 제외"
    assert acts[0]["content"] == "[판정:결함] 노즐 청소"
    assert acts[0]["result_status"] == "NORMAL" and acts[0]["effective"] is True
    assert acts[0]["defect_codes"] == ["C01"]


def test_past_actions_stay_within_own_process(people):
    """과거 조치는 담당 공정 안에서만, 관리자는 전부 — 공유 현장 지식과 달리 조치 메모는 다른 공정의
    상세 기록이다 (NFR-13 · US-17, 11-10 결정 A)."""
    w, o, m = login_as(people, "worker"), login_as(people, "other"), login_as(people, "manager")
    mine = _inspection(people, w, ["C01"])
    w.post(f"/api/inspections/{mine}/actions", json={"content": "[판정:결함] 노즐 청소"})
    theirs = _inspection(people, o, ["C01"], people["p_other"])
    o.post(f"/api/inspections/{theirs}/actions", json={"content": "[판정:결함] 가스 유량 상향"})
    now = _inspection(people, w, ["C01"])

    seen = {a["inspection_id"] for a in w.get(f"/api/inspections/{now}/similar").json()["actions"]}
    assert mine in seen and theirs not in seen
    seen_m = {
        a["inspection_id"] for a in m.get(f"/api/inspections/{now}/similar").json()["actions"]
    }
    assert {mine, theirs} <= seen_m


def test_recommendation_skips_actions_without_memo_text(people):
    """현장 지식이 없을 때 추천은 글이 있는 효과 있던 조치 — 「[판정:정상] (메모 없음)」 은 건너뛴다."""
    w = login_as(people, "worker")
    empty = _inspection(people, w, ["C01"])
    w.post(
        f"/api/inspections/{empty}/actions",
        json={"content": "[판정:정상] (메모 없음)", "result_status": "NORMAL"},
    )
    now = _inspection(people, w, ["C01"])

    out = w.get(f"/api/inspections/{now}/similar").json()

    assert out["recommendation"] != "[판정:정상] (메모 없음)"
    assert out["recommendation"] is None or "(메모 없음)" not in out["recommendation"]


def test_similar_works_without_embedding_model(people, monkeypatch):
    monkeypatch.setattr(embeddings, "_encode", lambda t: None)
    monkeypatch.setattr(embeddings, "available", lambda: False)
    m = login_as(people, "manager")
    kid = _knowhow(m, "기공", "노즐 청소", ["C01"])
    w = login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])

    out = w.get(f"/api/inspections/{iid}/similar").json()

    assert [k["knowhow_id"] for k in out["knowhow"]] == [kid]
    assert out["knowhow"][0]["similarity"] is None, "모델 없으면 코드 필터만 — 유사도 없음"


def test_similar_respects_process_scope(people):
    w = login_as(people, "worker")
    iid = _inspection(people, w, ["C01"])

    assert login_as(people, "other").get(f"/api/inspections/{iid}/similar").status_code == 404


def test_similar_without_defects_returns_empty_lists(people):
    w = login_as(people, "worker")
    iid = _inspection(people, w, [])

    out = w.get(f"/api/inspections/{iid}/similar").json()

    assert out["defect_codes"] == [] and out["knowhow"] == [] and out["actions"] == []
    assert out["recommendation"] is None


def test_embed_knowhow_script_fills_missing_rows(people):
    m = login_as(people, "manager")
    kid = _knowhow(m, "기공", "노즐 청소", ["C01"])
    with SessionLocal() as s:
        k = s.get(Knowhow, kid)
        k.embedding = None
        s.commit()
    from scripts.embed_knowhow import embed_missing

    assert embed_missing() >= 1
    with SessionLocal() as s:
        assert s.get(Knowhow, kid).embedding is not None


@pytest.mark.parametrize("prefix", ["query", "passage"])
def test_embedding_prefixes_follow_e5(monkeypatch, prefix):
    seen = []
    monkeypatch.setattr(embeddings, "_encode", lambda t: seen.append(t) or [0.0])

    getattr(embeddings, f"embed_{prefix}")("기공")

    assert seen == [f"{prefix}: 기공"]
