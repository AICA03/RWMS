"""공정 단위 TASK(FR-24). 결함·판단보류 판정에만 생긴다(`inspections.py`의
`create_inspection`) — 정상 판정은 TASK가 없다. 해제 경로는 명시적 확인
(`acknowledge`, 이 파일)과 조치기록 저장(`inspections.py`의 `create_action`,
`ack_source="ACTION_SAVED"`) 둘뿐이다(ADR-005).

⚠️ TASK 완료 기준은 팀도 아직 미확정이다(설계서 "미확정" — 재검사 후
추가조치가 필요할 때 최종완료를 어떻게 판단할지). `complete_task`는 "지금
담당자가 완료로 표시"하는 최소 구현이다.

Task 테이블엔 process_id가 없어(inspection_id로만 연결) 접근제어는
`app.db.access`를 그대로 못 쓰고, Inspection과 조인해 같은 규칙을 직접
적용한다.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.access import require_process
from app.db.models import Inspection, Task
from app.schemas.tasks import TaskOut

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


def _to_out(task: Task, process_id: int) -> TaskOut:
    return TaskOut(
        task_id=task.task_id,
        inspection_id=task.inspection_id,
        process_id=process_id,
        status=task.status,
        acknowledged_by=task.acknowledged_by,
        acknowledged_at=task.acknowledged_at,
        ack_source=task.ack_source,
        completed_by=task.completed_by,
        completed_at=task.completed_at,
        created_at=task.created_at,
    )


def _get_task_with_process(db: Session, task_id: int) -> tuple[Task, int]:
    row = db.execute(
        select(Task, Inspection.process_id)
        .join(Inspection, Task.inspection_id == Inspection.inspection_id)
        .where(Task.task_id == task_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "TASK를 찾을 수 없습니다")
    return row


@router.get("", response_model=list[TaskOut])
def list_tasks(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
    task_status: str | None = None,
) -> list[TaskOut]:
    stmt = select(Task, Inspection.process_id).join(
        Inspection, Task.inspection_id == Inspection.inspection_id
    )
    if not who.principal.is_manager:
        if not who.principal.process_ids:
            return []
        stmt = stmt.where(Inspection.process_id.in_(who.principal.process_ids))
    if task_status is not None:
        stmt = stmt.where(Task.status == task_status)
    stmt = stmt.order_by(Task.created_at.desc())

    rows = db.execute(stmt).all()
    return [_to_out(task, process_id) for task, process_id in rows]


@router.patch("/{task_id}/acknowledge", response_model=TaskOut)
def acknowledge_task(
    task_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> TaskOut:
    task, process_id = _get_task_with_process(db, task_id)
    require_process(who.principal, process_id)

    if task.status == "NEW":
        task.status = "ACKNOWLEDGED"
        task.acknowledged_by = who.user.user_id
        task.acknowledged_at = dt.datetime.now(dt.timezone.utc)
        task.ack_source = "EXPLICIT"
        db.commit()
        db.refresh(task)
    return _to_out(task, process_id)


@router.patch("/{task_id}/complete", response_model=TaskOut)
def complete_task(
    task_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> TaskOut:
    task, process_id = _get_task_with_process(db, task_id)
    require_process(who.principal, process_id)

    task.completed_by = who.user.user_id
    task.completed_at = dt.datetime.now(dt.timezone.utc)
    db.commit()
    db.refresh(task)
    return _to_out(task, process_id)
