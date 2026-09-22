"""스키마와 접근 제어가 실제로 동작하는지 확인한다.

  python scripts/smoke_test.py

**끝나면 자기가 만든 것을 지운다.** 시드와 적재 데이터는 건드리지 않는다.

접근 제어(FR-22·NFR-13)는 필수(M)이고 나중에 끼워 넣기가 가장 어렵다.
설계만 해두고 넘어가면 구현할 때 조용히 새는 곳이 생긴다.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.access import (
    AccessDenied,
    Principal,
    require_process,
    scope_inspections,
    scope_statistics,
)
from app.db.models import (
    ActionRecord,
    AppUser,
    Inspection,
    InspectionDefect,
    Process,
    Task,
    WeldSample,
)
from app.db.session import SessionLocal
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError, IntegrityError

TAG = "__smoke__"
passed = failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}  {detail}")


def main() -> int:
    with SessionLocal() as s:
        procs = {
            (p.line_code, p.process_no): p.process_id
            for p in s.scalars(select(Process))
        }
        if len(procs) < 6:
            print("공정 시드가 없다. scripts/seed.py 를 먼저 돌린다.")
            return 1
        a1, a3, b1 = procs[("A", 1)], procs[("A", 3)], procs[("B", 1)]

        sample = s.scalar(select(WeldSample).limit(1))
        if sample is None:
            print("샘플이 없다. scripts/load_intel.py 를 먼저 돌린다.")
            return 1

        kildong = s.scalar(select(AppUser).where(AppUser.login_id == "W0001"))
        manager = s.scalar(select(AppUser).where(AppUser.login_id == "M0001"))

        # 로그인 시점에 확정되는 값 (설계서 3.10)
        worker = Principal(
            kildong.user_id, "WORKER", tuple(kildong.process_ids or ()), ("A",)
        )
        admin = Principal(manager.user_id, "MANAGER")

        print("\n=== 판정 3건 생성 (A1 · A3 · B1) ===")
        made = []
        for pid, status in ((a1, "DEFECT"), (a3, "NORMAL"), (b1, "HOLD")):
            i = Inspection(
                sample_id=sample.sample_id,
                process_id=pid,
                status=status,
                threshold=0.800,
                is_conflict=(status == "HOLD"),
                severity_note=TAG,
            )
            s.add(i)
            made.append(i)
        s.flush()
        print(f"  inspection_id = {[i.inspection_id for i in made]}")

        # ── 접근 제어 ──────────────────────────────────────────────
        print("\n=== 접근 제어 ===")
        ids = {i.inspection_id for i in made}

        seen = set(
            s.scalars(
                scope_inspections(
                    select(Inspection.inspection_id).where(
                        Inspection.inspection_id.in_(ids)
                    ),
                    worker,
                )
            )
        )
        check(
            "작업자는 담당 공정(A1)만 본다",
            seen == {made[0].inspection_id},
            f"실제 {seen}",
        )

        seen_m = set(
            s.scalars(
                scope_inspections(
                    select(Inspection.inspection_id).where(
                        Inspection.inspection_id.in_(ids)
                    ),
                    admin,
                )
            )
        )
        check("관리자는 전부 본다", seen_m == ids, f"실제 {seen_m}")

        nobody = Principal(kildong.user_id, "WORKER", (), ())
        seen_n = set(
            s.scalars(
                scope_inspections(
                    select(Inspection.inspection_id).where(
                        Inspection.inspection_id.in_(ids)
                    ),
                    nobody,
                )
            )
        )
        check("담당 없는 작업자는 아무것도 못 본다", seen_n == set(), f"실제 {seen_n}")

        try:
            require_process(worker, b1)
            check("담당 밖 쓰기는 막힌다", False, "예외가 안 났다")
        except AccessDenied:
            check("담당 밖 쓰기는 막힌다", True)
        try:
            require_process(worker, a1)
            check("담당 안 쓰기는 통과한다", True)
        except AccessDenied as e:
            check("담당 안 쓰기는 통과한다", False, str(e))

        # 통계는 라인 범위 — 공정 범위와 다르다
        stat = (
            select(Inspection.inspection_id)
            .join(Process, Process.process_id == Inspection.process_id)
            .where(Inspection.inspection_id.in_(ids))
        )
        seen_s = set(s.scalars(scope_statistics(stat, worker)))
        check(
            "통계는 라인(A) 단위라 A1·A3 둘 다 잡힌다",
            seen_s == {made[0].inspection_id, made[1].inspection_id},
            f"실제 {seen_s}",
        )
        check("라인 범위 != 공정 범위", seen_s != seen)

        # ── 제약 ───────────────────────────────────────────────────
        print("\n=== CHECK 제약 ===")
        for field, bad, label in (
            ("status", "WRONG", "판정 상태"),
            ("severity_grade", "WRONG", "심각도 등급"),
        ):
            sp = s.begin_nested()
            try:
                kw = dict(
                    sample_id=sample.sample_id,
                    process_id=a1,
                    status="NORMAL",
                    threshold=0.8,
                    severity_note=TAG,
                )
                kw[field] = bad
                s.add(Inspection(**kw))
                s.flush()
                sp.rollback()
                check(f"{label} 잘못된 값 거부", False, "들어가 버렸다")
            except (IntegrityError, DBAPIError):
                sp.rollback()
                check(f"{label} 잘못된 값 거부", True)

        sp = s.begin_nested()
        try:
            s.add(Process(line_code="C", process_no=1))
            s.flush()
            sp.rollback()
            check("라인 코드 C 거부 (line 테이블 대신 CHECK)", False, "들어가 버렸다")
        except (IntegrityError, DBAPIError):
            sp.rollback()
            check("라인 코드 C 거부 (line 테이블 대신 CHECK)", True)

        # FR-06 의 재검사 상태. 다른 코드 컬럼은 제약이 있는데 여기만 없었다.
        sp = s.begin_nested()
        try:
            s.add(
                ActionRecord(
                    inspection_id=made[0].inspection_id,
                    content=TAG,
                    result_status="WRONG",
                    performed_by=kildong.user_id,
                )
            )
            s.flush()
            sp.rollback()
            check("재검사 결과 잘못된 값 거부", False, "들어가 버렸다")
        except (IntegrityError, DBAPIError):
            sp.rollback()
            check("재검사 결과 잘못된 값 거부", True)

        for good in ("NORMAL", "PARTIAL_IMPROVED", "SAME", "OTHER_DEFECT"):
            sp = s.begin_nested()
            try:
                s.add(
                    ActionRecord(
                        inspection_id=made[0].inspection_id,
                        content=TAG,
                        result_status=good,
                        performed_by=kildong.user_id,
                    )
                )
                s.flush()
                sp.rollback()
                check(f"재검사 결과 {good} 통과", True)
            except (IntegrityError, DBAPIError) as e:
                sp.rollback()
                check(f"재검사 결과 {good} 통과", False, str(e)[:60])

        # ── TASK ───────────────────────────────────────────────────
        print("\n=== TASK ===")
        t = Task(inspection_id=made[0].inspection_id, status="NEW")
        s.add(t)
        s.flush()
        check("결함 판정에 TASK 생성", t.task_id is not None)
        check("미처리 = completed_at IS NULL", t.completed_at is None)

        sp = s.begin_nested()
        try:
            s.add(Task(inspection_id=made[0].inspection_id, status="NEW"))
            s.flush()
            sp.rollback()
            check("판정 1건당 TASK 1개 (UNIQUE)", False, "둘째가 들어갔다")
        except (IntegrityError, DBAPIError):
            sp.rollback()
            check("판정 1건당 TASK 1개 (UNIQUE)", True)

        # 확인 축과 조치 축은 서로를 바꾸지 않는다 (B-8.5)
        t.status = "ACKNOWLEDGED"
        t.acknowledged_by = kildong.user_id
        t.acknowledged_at = dt.datetime.now(dt.timezone.utc)
        t.ack_source = "EXPLICIT"
        s.flush()
        check("확인해도 완료가 아니다", t.completed_at is None)

        # 미처리 목록 질의 (설계서 6장)
        pending = s.scalars(
            select(Task.task_id)
            .join(Inspection, Inspection.inspection_id == Task.inspection_id)
            .where(Inspection.process_id == a1, Task.completed_at.is_(None))
        ).all()
        check("확인된 것도 미처리 목록에 남는다", t.task_id in pending)

        # ── 다중 라벨 ──────────────────────────────────────────────
        print("\n=== 다중 라벨 ===")
        for code, p in (("C01", 0.91), ("C06", 0.88), ("C02", 0.10)):
            s.add(
                InspectionDefect(
                    inspection_id=made[0].inspection_id,
                    defect_code=code,
                    probability=p,
                    is_over_threshold=p >= 0.8,
                )
            )
        s.flush()
        over = s.scalars(
            select(InspectionDefect.defect_code).where(
                InspectionDefect.inspection_id == made[0].inspection_id,
                InspectionDefect.is_over_threshold,
            )
        ).all()
        check(
            "복합 결함은 두 행이 동시에 참 (C01+C06)",
            set(over) == {"C01", "C06"},
            f"실제 {over}",
        )
        n_all = s.scalar(
            select(func.count())
            .select_from(InspectionDefect)
            .where(InspectionDefect.inspection_id == made[0].inspection_id)
        )
        check("임계값 미만도 저장한다", n_all == 3, f"실제 {n_all}")

        # ── 정리 ───────────────────────────────────────────────────
        s.rollback()

    with SessionLocal() as s:
        left = s.scalar(
            select(func.count())
            .select_from(Inspection)
            .where(Inspection.severity_note == TAG)
        )
        check(
            "\n=== 정리 ===\n  시험 데이터가 남지 않았다", left == 0, f"{left}건 남음"
        )

    print(f"\n{'=' * 44}\n  통과 {passed} / 실패 {failed}\n{'=' * 44}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
