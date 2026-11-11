"""`scripts/migrate_rhlh.py` 회귀 (11-11, 소민 PR 153 댓글).

임시 스키마에 11-10 이전 모양(공정 6행)의 표를 만들고 그 연결로 스크립트를 돌린다. 끝나면 롤백 —
실제 표는 건드리지 않는다. 부품 side 는 실제 부품표(`services/part_side.csv`)에서 하나씩 고른다.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import text

from app.db.session import engine
from app.services import part_side

_spec = importlib.util.spec_from_file_location(
    "migrate_rhlh", Path(__file__).resolve().parents[1] / "scripts" / "migrate_rhlh.py"
)
migrate_rhlh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migrate_rhlh)

RH, LH = 1, 2
LH_PART = next(k for k, v in part_side.table().items() if v == "LH")
RH_PART = next(k for k, v in part_side.table().items() if v == "RH")

OLD_SCHEMA = """
CREATE TABLE process (process_id BIGSERIAL PRIMARY KEY, line_code VARCHAR(1), process_no INT, name TEXT);
CREATE TABLE inspection (inspection_id BIGINT PRIMARY KEY, sample_id TEXT, process_id BIGINT);
CREATE TABLE supervisor_call (call_id BIGINT PRIMARY KEY, inspection_id BIGINT, process_id BIGINT);
CREATE TABLE report (report_id BIGINT PRIMARY KEY, process_id BIGINT);
CREATE TABLE app_user (user_id BIGINT PRIMARY KEY, login_id TEXT, role TEXT, process_ids BIGINT[]);
CREATE TABLE user_session (user_id BIGINT, process_ids BIGINT[]);
INSERT INTO process (line_code, process_no, name) VALUES
  ('A',1,'A1'),('A',2,'A2'),('A',3,'A3'),('B',1,'B1'),('B',2,'B2'),('B',3,'B3');
"""


@pytest.fixture()
def conn():
    """임시 스키마만 보이는 연결. 테스트가 끝나면 스키마째 롤백한다."""
    with engine.connect() as c:
        tx = c.begin()
        c.execute(text("CREATE SCHEMA mig_rhlh_test"))
        c.execute(text("SET LOCAL search_path TO mig_rhlh_test"))
        yield c
        tx.rollback()


def _old_db(c) -> None:
    for stmt in OLD_SCHEMA.strip().split(";\n"):
        c.execute(text(stmt))
    c.execute(
        text("INSERT INTO inspection VALUES (:i, :s, :p)"),
        [
            {"i": 1, "s": f"field/{LH_PART}", "p": 4},  # 옛 B1 에 있던 LH 부품
            {
                "i": 2,
                "s": f"field/{RH_PART}",
                "p": 4,
            },  # 옛 B1 에 잘못 있던 RH 부품 → 부품표가 이긴다
            {"i": 3, "s": "intel-a2", "p": 2},  # Intel 은 옛 라인: A2 → RH
            {"i": 4, "s": "intel-b3", "p": 6},  # B3 → LH
        ],
    )
    c.execute(
        text("INSERT INTO supervisor_call VALUES (:c, :i, :p)"),
        [
            {
                "c": 1,
                "i": 1,
                "p": 4,
            },  # LH 판정에 연결 — 종전 판은 2 로 맞춘 뒤 A2(2) → RH 로 다시 바꿨다
            {"c": 2, "i": 2, "p": 4},  # RH 로 옮겨지는 판정에 연결
            {"c": 3, "i": 3, "p": 2},
            {"c": 4, "i": None, "p": 5},  # 판정 없음: B2 → LH
            {"c": 5, "i": None, "p": 2},  # 판정 없음: A2 → RH
        ],
    )
    c.execute(
        text("INSERT INTO report VALUES (:r, :p)"),
        [{"r": 1, "p": 4}, {"r": 2, "p": 2}, {"r": 3, "p": None}],
    )
    c.execute(
        text("INSERT INTO app_user VALUES (:u, :l, :r, :p)"),
        [
            {"u": 1, "l": "20240003", "r": "WORKER", "p": [1]},  # 시드: LH 고정
            {"u": 2, "l": "w-b", "r": "WORKER", "p": [4, 5]},  # B 라인 둘 → LH 하나
            {"u": 3, "l": "mgr", "r": "MANAGER", "p": [1, 2]},
        ],
    )


def _col(c, sql: str) -> dict:
    return dict(c.execute(text(sql)).all())


def test_migration_keeps_lh_calls_on_lh(conn):
    _old_db(conn)
    migrate_rhlh.run(conn, dry_run=False)

    assert _col(conn, "SELECT inspection_id, process_id FROM inspection") == {
        1: LH,
        2: RH,
        3: RH,
        4: LH,
    }
    calls = _col(conn, "SELECT call_id, process_id FROM supervisor_call")
    assert calls[1] == LH, "LH 판정에 연결된 호출은 LH 로 남는다"
    assert calls == {1: LH, 2: RH, 3: RH, 4: LH, 5: RH}
    assert _col(conn, "SELECT report_id, process_id FROM report") == {1: LH, 2: RH, 3: None}
    assert _col(conn, "SELECT login_id, process_ids FROM app_user") == {
        "20240003": [LH],
        "w-b": [LH],
        "mgr": [],
    }
    assert _col(conn, "SELECT process_id, code FROM process") == {1: "RH", 2: "LH"}
    assert migrate_rhlh.sync_calls(conn, dry_run=True) == 0, "연결된 호출과 판정의 공정이 전부 같다"


def test_dry_run_changes_nothing(conn):
    _old_db(conn)
    before = [
        conn.execute(text(f"SELECT * FROM {t} ORDER BY 1")).all()
        for t in ("process", "inspection", "supervisor_call", "report", "app_user")
    ]
    migrate_rhlh.run(conn, dry_run=True)
    after = [
        conn.execute(text(f"SELECT * FROM {t} ORDER BY 1")).all()
        for t in ("process", "inspection", "supervisor_call", "report", "app_user")
    ]
    assert after == before


def test_rerun_repairs_calls_broken_by_the_old_script_and_is_idempotent(conn):
    """11-11 이전 판으로 옮긴 DB — LH 판정의 호출이 RH 로 가 있다. 다시 돌리면 그 호출만 맞춘다."""
    _old_db(conn)
    migrate_rhlh.run(conn, dry_run=False)
    conn.execute(
        text("UPDATE supervisor_call SET process_id = 1 WHERE call_id = 1")
    )  # 옛 버그 재현
    conn.execute(
        text("UPDATE supervisor_call SET process_id = 1 WHERE call_id = 4")
    )  # 판정 없는 호출

    migrate_rhlh.run(conn, dry_run=True)
    assert _col(conn, "SELECT call_id, process_id FROM supervisor_call")[1] == RH, (
        "dry-run 은 그대로"
    )

    migrate_rhlh.run(conn, dry_run=False)
    calls = _col(conn, "SELECT call_id, process_id FROM supervisor_call")
    assert calls[1] == LH
    assert calls[4] == RH, "판정에 연결되지 않은 호출은 보정하지 않는다"

    migrate_rhlh.run(conn, dry_run=False)
    assert _col(conn, "SELECT call_id, process_id FROM supervisor_call") == calls
