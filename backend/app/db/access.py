"""접근 제어. FR-22·NFR-13은 필수(M)이고 수용 기준이 "화면과 데이터 요청
모두에서 담당 외 작업의 무단 조회·변경 차단"이다.

**모든 판정 계열 조회는 여기를 거친다.** 엔드포인트마다 손으로 조건을 붙이면
반드시 한 군데를 빠뜨리고, 빠뜨린 곳은 조용히 열려 있는다 (설계서 5장).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select

from app.db.models import Inspection, Process

ROLE_WORKER = "WORKER"
ROLE_MANAGER = "MANAGER"


class AccessDenied(Exception):
    """담당 범위 밖 접근."""


@dataclass(frozen=True)
class Principal:
    """로그인 시점에 확정해 세션에 싣는 값 (설계서 3.10·3.11).

    근무 중에 관리자가 담당을 바꿔도 이 값은 그대로다. 재로그인해야 반영된다.
    """

    user_id: int
    role: str
    process_ids: tuple[int, ...] = ()
    line_codes: tuple[str, ...] = ()

    @property
    def is_manager(self) -> bool:
        return self.role == ROLE_MANAGER


def scope_by_process(stmt: Select, process_column, who: Principal) -> Select:
    """공정 컬럼을 가진 어떤 조회에든 담당 공정 조건을 건다. **규칙은 이 함수 하나다.**

    작업자에게 담당 공정 밖은 **예외 없이** 막힌다. 관리자는 전체다.
    `process_column`은 `Inspection.process_id`·`SupervisorCall.process_id`처럼
    stmt가 이미 참조하는 컬럼이다.
    """
    if who.is_manager:
        return stmt
    if not who.process_ids:
        # 담당이 없는 작업자는 아무것도 못 본다. 빈 IN 절은 모두 거짓이라
        # 그대로 두면 되지만, 의도를 드러내려고 명시한다.
        return stmt.where(process_column.in_([]))
    return stmt.where(process_column.in_(who.process_ids))


def scope_inspections(stmt: Select, who: Principal) -> Select:
    """판정 계열 조회에 담당 공정 조건을 건다. 심각도 판정과 조치 기록도 마찬가지다.

    호출하는 쪽은 stmt가 Inspection을 이미 참조하고 있어야 한다.
    """
    return scope_by_process(stmt, Inspection.process_id, who)


def scope_statistics(stmt: Select, who: Principal) -> Select:
    """통계 조회에 라인 조건을 건다.

    **라인 범위와 공정 범위는 다르다.** 라인 통계를 볼 수 있다고 그 라인의
    모든 공정 상세를 열 수 있는 것이 아니다. stmt는 Process를 조인해 두어야
    한다.
    """
    if who.is_manager:
        return stmt
    if not who.line_codes:
        return stmt.where(Process.line_code.in_([]))
    return stmt.where(Process.line_code.in_(who.line_codes))


def require_process(who: Principal, process_id: int) -> None:
    """쓰기 직전에 부르는 검사. 조회 조건으로는 막을 수 없는 경로를 막는다."""
    if who.is_manager:
        return
    if process_id not in who.process_ids:
        # 응답 본문에 그대로 나가므로 사용자·공정 ID를 적지 않는다
        raise AccessDenied("담당 공정 밖 작업입니다")
