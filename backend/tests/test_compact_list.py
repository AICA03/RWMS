"""가벼운 목록 — GET /api/inspections?compact=true (11-23).

화면들이 최근 판정 1,000건을 통째로 받는데, 무게의 4분의 3이 비드마다 붙는 결함 종류별 확률이었다
(200건 한 쪽 1.45MB 중 비드 1.06MB). 목록 화면은 기준을 넘은 결함만 쓰므로 `compact=true` 면 기준을 넘지
않은 확률 행을 뺀다. 그 밖의 값과 기본 응답은 그대로여야 한다.
"""

from __future__ import annotations

from conftest import login_as
from test_history_filters import _inspection

from app.db.models import Inspection, InspectionDefect
from app.db.session import SessionLocal

BEADS = [
    {
        "bead_no": 1,
        "image_no": 0,
        "status": "DEFECT",
        "image_score": 0.91,
        "defects": [
            {"defect_code": "C01", "probability": 0.91, "is_over_threshold": True},
            {"defect_code": "C02", "probability": 0.12, "is_over_threshold": False},
        ],
    },
    {
        "bead_no": 2,
        "image_no": 0,
        "status": "NORMAL",
        "image_score": 0.2,
        "defects": [{"defect_code": "C01", "probability": 0.2, "is_over_threshold": False}],
    },
]


def _with_mixed_defects(people) -> int:
    """기준을 넘은 결함과 안 넘은 결함이 섞인 판정 1건 (판정 행과 비드 둘 다)."""
    iid = _inspection(people)
    with SessionLocal() as s:
        # 더미 모델은 결함 확률 행을 남기지 않는다 — 직접 넣는다
        s.add_all(
            [
                InspectionDefect(
                    inspection_id=iid, defect_code="C01", probability=0.91, is_over_threshold=True
                ),
                InspectionDefect(
                    inspection_id=iid, defect_code="C02", probability=0.12, is_over_threshold=False
                ),
            ]
        )
        s.get(Inspection, iid).beads = BEADS
        s.commit()
    return iid


def _over(defects: list[dict]) -> list[dict]:
    return [d for d in defects if d["is_over_threshold"]]


def test_compact_keeps_only_over_threshold_defects_and_nothing_else_changes(people):
    iid = _with_mixed_defects(people)
    w = login_as(people, "worker")
    full = w.get(f"/api/inspections?ids={iid}").json()[0]
    slim = w.get(f"/api/inspections?ids={iid}&compact=true").json()[0]

    assert len(full["defects"]) >= 2 and len(_over(full["defects"])) == 1
    assert [len(b["defects"]) for b in full["beads"]] == [2, 1]

    assert slim["defects"] == _over(full["defects"])
    assert [b["defects"] for b in slim["beads"]] == [_over(b["defects"]) for b in full["beads"]]
    assert [len(b["defects"]) for b in slim["beads"]] == [1, 0], "정상 비드는 빈 목록"

    def rest(body: dict) -> dict:
        beads = [{k: v for k, v in b.items() if k != "defects"} for b in body["beads"]]
        return {k: v for k, v in body.items() if k not in ("defects", "beads")} | {"beads": beads}

    assert rest(slim) == rest(full), "결함 확률 말고는 같은 응답"


def test_compact_applies_to_paged_list_and_default_is_unchanged(people):
    iid = _with_mixed_defects(people)
    w = login_as(people, "worker")

    def row(query: str) -> dict:
        r = w.get(f"/api/inspections?limit=200&{query}")
        assert r.status_code == 200, r.text
        return next(i for i in r.json() if i["inspection_id"] == iid)

    assert len(row("compact=true")["defects"]) == 1
    assert len(row("compact=false")["defects"]) >= 2
    assert row("") == row("compact=false"), "안 주면 지금까지와 같다"
    assert row("") == w.get(f"/api/inspections/{iid}").json(), "상세는 언제나 전체"
