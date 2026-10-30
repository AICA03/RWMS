"""ReportAgent — 유일한 LLM Agent(ARCHITECTURE.md "자동화 수준"). 3차 MVP 코드다.
Supervisor 라우팅이나 프레임워크(LangChain 등) 없이 SDK를 직접 호출한다
(노션 9/17 아키텍처 회의 Q3). 제공자는 미정이라 지금의 Anthropic 은 잠정이다.

검색은 defect_codes 배열 1차 필터까지만 한다 — embedding 2차 검색(pgvector,
`intfloat/multilingual-e5-base`)은 아직 안 붙였다(`app/api/knowhow.py` 참고,
Knowhow.embedding이 항상 비어 있음).

`ANTHROPIC_API_KEY`가 없으면 LLM 호출 없이 집계 통계만으로 된 더미 초안을
돌려준다 — `app/services/ml_bridge.py`의 더미와 같은 패턴. 수치 판정에는
관여하지 않는다(AIR-04) — 여기서 만드는 건 보고서 문안뿐이다.
"""

from __future__ import annotations

import datetime as dt
import os
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.access import Principal, scope_inspections
from app.db.models import ActionRecord, AppUser, Inspection, InspectionDefect, Knowhow, Task
from app.services import memo_translation
from app.services.ml_bridge import DEFECT_NAMES

REPORT_AGENT_MODEL = os.getenv("REPORT_AGENT_MODEL", "claude-sonnet-5")


def _client():
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    import anthropic  # 지연 import — 키 없으면 패키지 로드 자체를 생략

    return anthropic.Anthropic(api_key=api_key)


def _call_llm(prompt: str) -> str | None:
    client = _client()
    if client is None:
        return None
    response = client.messages.create(
        model=REPORT_AGENT_MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in response.content if block.type == "text")


def polish_draft(report_type: str, sections_text: str) -> str | None:
    """구역 초안 전문을 LLM 이 다듬는다 (10-21). 키가 없으면 None — 호출하는 쪽이 전문을 그대로 쓴다.

    수치·구역 제목·[확인 필요] 표시는 그대로 두게 한다. 판정에는 관여하지 않는다 (AIR-04).
    """
    prompt = (
        f"다음은 용접 품질 {report_type} 보고서의 구역별 초안이다. 구역 제목과 순서, 모든 수치와 작업 "
        "ID(W-…), '[확인 필요]'·'[관리자 입력 필요]' 표시는 그대로 두고 문장만 자연스러운 보고서 문체의 "
        "한국어로 다듬어라. 없는 사실을 보태지 마라.\n\n" + sections_text
    )
    return _call_llm(prompt)


def _defect_frequency(db: Session, inspection_ids: list[int]) -> Counter:
    if not inspection_ids:
        return Counter()
    rows = db.scalars(
        select(InspectionDefect.defect_code).where(
            InspectionDefect.inspection_id.in_(inspection_ids),
            InspectionDefect.is_over_threshold.is_(True),
        )
    )
    return Counter(rows)


def _related_knowhow(db: Session, defect_codes: list[str]) -> list[Knowhow]:
    if not defect_codes:
        return []
    return list(db.scalars(select(Knowhow).where(Knowhow.defect_codes.overlap(defect_codes))))


def draft_quality_report(
    db: Session,
    principal: Principal,
    period_from: dt.date | None,
    period_to: dt.date | None,
) -> tuple[str, list[dict]]:
    """기간 선택 품질 보고서(POS 방식, FR-08)."""
    stmt = scope_inspections(select(Inspection), principal)
    if period_from is not None:
        stmt = stmt.where(Inspection.inspected_at >= period_from)
    if period_to is not None:
        stmt = stmt.where(Inspection.inspected_at < period_to)
    inspections = list(db.scalars(stmt))

    total = len(inspections)
    by_status = Counter(i.status for i in inspections)
    defect_freq = _defect_frequency(db, [i.inspection_id for i in inspections])
    knowhow = _related_knowhow(db, list(defect_freq.keys()))

    citations = [
        {"source_type": "INSPECTION", "source_id": str(i.inspection_id)} for i in inspections
    ] + [{"source_type": "KNOWHOW", "source_id": str(k.knowhow_id)} for k in knowhow]

    stats_text = (
        f"기간: {period_from or '전체'} ~ {period_to or '전체'}\n"
        f"총 판정 {total}건 — 정상 {by_status.get('NORMAL', 0)} / "
        f"결함 {by_status.get('DEFECT', 0)} / 판단보류 {by_status.get('HOLD', 0)}\n"
        "결함 종류별 빈도: "
        + (
            ", ".join(f"{DEFECT_NAMES.get(c, c)} {n}건" for c, n in defect_freq.most_common())
            or "(없음)"
        )
    )
    knowhow_text = "\n".join(f"- {k.title or '(제목없음)'}: {k.content}" for k in knowhow)

    prompt = (
        "다음은 용접 품질 판정 집계 데이터다. 이 데이터를 근거로 기간별 품질 "
        "보고서 초안을 한국어로 작성해라. 수치는 지어내지 말고 주어진 것만 써라.\n\n"
        f"[집계]\n{stats_text}\n\n[관련 노하우]\n{knowhow_text or '(없음)'}"
    )
    draft = _call_llm(prompt)
    if draft is None:
        draft = "[ANTHROPIC_API_KEY 미설정 — 초안 생성 생략, 집계만 표시]\n\n" + stats_text
    return draft, citations


def draft_handover_report(db: Session, principal: Principal) -> tuple[str, list[dict]]:
    """교대 인수인계(FR-25) — 기간이 아니라 "지금 열려 있는 TASK" 기준으로 모은다."""
    stmt = (
        select(Task, Inspection)
        .join(Inspection, Task.inspection_id == Inspection.inspection_id)
        .where(Task.completed_at.is_(None))
    )
    stmt = scope_inspections(stmt, principal)
    rows = db.execute(stmt).all()

    citations = [
        {"source_type": "INSPECTION", "source_id": str(insp.inspection_id)} for _, insp in rows
    ]

    last_actions = {}
    for _, insp in rows:
        last_actions[insp.inspection_id] = db.scalars(
            select(ActionRecord)
            .where(ActionRecord.inspection_id == insp.inspection_id)
            .order_by(ActionRecord.performed_at.desc())
        ).first()
    # 조치 content 는 영어로 저장된다 (10-26 메모 다국어) — 초안을 만드는 관리자 계정 언어로 바꿔 넣는다
    language = db.get(AppUser, principal.user_id).language
    shown = memo_translation.localize(
        db, [a for a in last_actions.values() if a is not None], language
    )

    lines = []
    for task, insp in rows:
        action = last_actions[insp.inspection_id]
        last_action = shown[action.action_id][0] if action else "(조치 기록 없음)"
        lines.append(
            f"- TASK #{task.task_id} (공정 {insp.process_id}, 판정 #{insp.inspection_id}, "
            f"상태 {task.status}, 판정결과 {insp.status}): 최근 조치 — {last_action}"
        )
    open_text = "\n".join(lines) or "(미처리 TASK 없음)"

    prompt = (
        "다음은 교대 인수인계 시점에 아직 완료되지 않은 TASK 목록이다. 다음 "
        "근무자가 바로 읽고 무엇부터 처리해야 하는지 알 수 있게 한국어로 "
        "인수인계 초안을 작성해라. 목록에 없는 내용은 지어내지 마라.\n\n"
        f"[미처리 TASK]\n{open_text}"
    )
    draft = _call_llm(prompt)
    if draft is None:
        draft = "[ANTHROPIC_API_KEY 미설정 — 초안 생성 생략, 목록만 표시]\n\n" + open_text
    return draft, citations
