"""기존 DB 를 공정 RH/LH 체계로 옮긴다 (11-10, 소민 14절 R1·R5·R9 · 설계서 v1.17).

  python scripts/migrate_rhlh.py           # 적용 (두 번 돌려도 안전)
  python scripts/migrate_rhlh.py --dry-run # 바꿀 내용만 출력

11-10 이전 스키마는 process 6행(A·B라인 × 1~3공정)이었다. 이 스크립트는
  1. process 1 → RH, 2 → LH 로 바꾸고 3~6 을 지운다 (process_id 1 = RH · 2 = LH 고정, 프론트와 약속)
  2. 판정(inspection)의 공정을 옮긴다 — 현장 샘플(`field/<part_no>`)은 **부품 side 표**(services/part_side.py),
     Intel 샘플은 옛 라인(A → RH, B → LH)
  3. 관리자 호출·보고서의 공정도 같은 규칙으로(호출은 판정이 있으면 그 판정의 공정)
  4. 계정·세션의 담당: 시드 4명은 R9 확정(RH = 20240001·20240002, LH = 20240003·20240004), 그 밖의
     작업자는 옛 담당을 라인으로 접어 **하나만** 남긴다(둘 다면 RH)
  5. 컬럼 line_code·process_no 삭제, code NOT NULL·UNIQUE·CHECK
새 DB 는 이 스크립트가 필요 없다 — seed.py 가 RH·LH 2행을 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import bindparam, text  # noqa: E402

from app.db.session import engine  # noqa: E402
from app.services import part_side  # noqa: E402

RH, LH = 1, 2
SEED_SIDES = {"20240001": "RH", "20240002": "RH", "20240003": "LH", "20240004": "LH"}


def _has_column(conn, table: str, column: str) -> bool:
    return bool(
        conn.scalar(
            text(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_name = :t AND column_name = :c"
            ),
            {"t": table, "c": column},
        )
    )


def migrate(dry_run: bool) -> None:
    with engine.begin() as conn:
        if not _has_column(conn, "process", "line_code"):
            print("이미 RH/LH 체계다 (process.line_code 없음). 제약만 확인한다.")
            _finish_schema(conn, dry_run)
            return

        old = {
            pid: (line, no)
            for pid, line, no in conn.execute(
                text("SELECT process_id, line_code, process_no FROM process ORDER BY process_id")
            )
        }
        by_line = {pid: (RH if line == "A" else LH) for pid, (line, _) in old.items()}
        print(f"옛 공정 {len(old)}행 → 라인 접기: {by_line}")

        # 판정 — 현장 샘플은 부품표, 나머지는 옛 라인
        field_rows = (
            conn.execute(
                text("SELECT DISTINCT sample_id FROM inspection WHERE sample_id LIKE 'field/%'")
            )
            .scalars()
            .all()
        )
        by_sample: dict[str, int] = {}
        unknown: list[str] = []
        for sid in field_rows:
            side = part_side.side_of(sid)
            if side is None:
                unknown.append(sid)
            else:
                by_sample[sid] = RH if side == "RH" else LH
        if unknown:
            print(
                f"⚠ 부품표에 없는 현장 샘플 {len(unknown)}개는 옛 라인으로 접는다: {unknown[:10]}"
            )
        print(f"현장 판정 샘플 {len(by_sample)}개는 부품 side 로 옮긴다")
        if not dry_run:
            for sid, pid in by_sample.items():
                conn.execute(
                    text("UPDATE inspection SET process_id = :p WHERE sample_id = :s"),
                    {"p": pid, "s": sid},
                )
            for old_pid, new_pid in by_line.items():
                conn.execute(
                    text(
                        "UPDATE inspection SET process_id = :n WHERE process_id = :o "
                        "AND sample_id NOT IN :moved"
                    ).bindparams(bindparam("moved", expanding=True)),
                    {"n": new_pid, "o": old_pid, "moved": list(by_sample) or [""]},
                )
            # 호출 — 판정이 있으면 그 판정의 (이미 옮긴) 공정, 없으면 옛 라인
            conn.execute(
                text(
                    "UPDATE supervisor_call c SET process_id = i.process_id "
                    "FROM inspection i WHERE i.inspection_id = c.inspection_id"
                )
            )
            for old_pid, new_pid in by_line.items():
                for table in ("supervisor_call", "report"):
                    conn.execute(
                        text(f"UPDATE {table} SET process_id = :n WHERE process_id = :o"),
                        {"n": new_pid, "o": old_pid},
                    )

        # 계정·세션 담당
        users = conn.execute(
            text("SELECT user_id, login_id, role, process_ids FROM app_user ORDER BY user_id")
        ).all()
        for uid, login, role, pids in users:
            if role != "WORKER":
                new = []
            elif login in SEED_SIDES:
                new = [RH if SEED_SIDES[login] == "RH" else LH]
            else:
                folded = sorted({by_line.get(p, p) for p in (pids or [])})
                new = folded[:1]
                if len(folded) > 1:
                    print(f"  {login}: 담당 {pids} → 라인이 둘이라 RH 만 남긴다")
            if list(pids or []) != new:
                print(f"  {login} ({role}) 담당 {pids} → {new}")
                if not dry_run:
                    conn.execute(
                        text("UPDATE app_user SET process_ids = :p WHERE user_id = :u"),
                        {"p": new, "u": uid},
                    )
                    conn.execute(
                        text("UPDATE user_session SET process_ids = :p WHERE user_id = :u"),
                        {"p": new, "u": uid},
                    )

        if dry_run:
            print("(dry-run) 스키마는 손대지 않았다")
            return
        conn.execute(text("ALTER TABLE process ADD COLUMN IF NOT EXISTS code VARCHAR(2)"))
        conn.execute(text("UPDATE process SET code = 'RH', name = 'RH' WHERE process_id = 1"))
        conn.execute(text("UPDATE process SET code = 'LH', name = 'LH' WHERE process_id = 2"))
        conn.execute(text("DELETE FROM process WHERE process_id NOT IN (1, 2)"))
        conn.execute(text("ALTER TABLE process DROP CONSTRAINT IF EXISTS uq_process_line_no"))
        conn.execute(text("ALTER TABLE process DROP CONSTRAINT IF EXISTS ck_process_line_code"))
        conn.execute(text("ALTER TABLE process DROP COLUMN IF EXISTS line_code"))
        conn.execute(text("ALTER TABLE process DROP COLUMN IF EXISTS process_no"))
        _finish_schema(conn, dry_run)
        print("완료: process 2행 (1 = RH · 2 = LH)")


def _finish_schema(conn, dry_run: bool) -> None:
    if dry_run:
        return
    conn.execute(text("ALTER TABLE process ALTER COLUMN code SET NOT NULL"))
    conn.execute(
        text(
            "DO $$ BEGIN "
            "IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_process_code') THEN "
            "ALTER TABLE process ADD CONSTRAINT ck_process_code CHECK (code IN ('RH','LH')); END IF; "
            "IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'process_code_key') THEN "
            "ALTER TABLE process ADD CONSTRAINT process_code_key UNIQUE (code); END IF; "
            "END $$"
        )
    )
    conn.execute(
        text(
            "SELECT setval(pg_get_serial_sequence('process', 'process_id'), "
            "GREATEST((SELECT MAX(process_id) FROM process), 1))"
        )
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    migrate(ap.parse_args().dry_run)
