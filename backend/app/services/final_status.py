"""확정 판정 — 모델 판정(`Inspection.status`)에 마지막 조치 기록을 반영한 상태. **규칙은 이 함수 하나다.**

마지막 조치의 `[판정:…]` 표시(정상 → NORMAL · 결함 → DEFECT · 그 밖(추가 검사 필요) → HOLD), 표시가
없으면 `result_status`(NORMAL 이면 NORMAL, 아니면 DEFECT), 조치가 없으면 모델 판정 (10-28,
API_REQUESTS.md 4절). 화면 `result-model.ts` 의 `toRecord`(`st`) 와 같은 규칙이라 서버·화면 숫자가 맞는다.
통계 `basis=final` · 이력 필터 `final_judge` · 보고서·인수인계(11-10 결정 C) 가 같이 쓴다.
조치 표시는 번역하지 않으므로 영어로 저장된 메모에도 `[판정:…]` 이 그대로 있다 (memo_translation.MARKER).
"""

from __future__ import annotations

from sqlalchemy import case, select

from app.db.models import ActionRecord, Inspection


def final_status():
    """(마지막 조치 서브쿼리, 확정 판정 식). 부르는 쪽이
    `outerjoin(last, last.c.inspection_id == Inspection.inspection_id)` 를 건다."""
    last = (
        select(ActionRecord.inspection_id, ActionRecord.content, ActionRecord.result_status)
        .distinct(ActionRecord.inspection_id)
        .order_by(
            ActionRecord.inspection_id,
            ActionRecord.performed_at.desc(),
            ActionRecord.action_id.desc(),
        )
        .subquery("last_action")
    )
    expr = case(
        (last.c.content.is_(None), Inspection.status),
        (last.c.content.like("[판정:정상]%"), "NORMAL"),
        (last.c.content.like("[판정:결함]%"), "DEFECT"),
        (last.c.content.like("[판정:%"), "HOLD"),
        (last.c.result_status == "NORMAL", "NORMAL"),
        else_="DEFECT",
    )
    return last, expr
