"""ReportAgent — 유일한 LLM 사용처(ARCHITECTURE.md "자동화 수준"). 보고서·인수인계의 **글**만 만든다.

구조(11-03): 근거는 DB 에서 결정적으로 모아 구역(sections)으로 만들고(report_sections · handover),
LLM 은 그 구역 전문을 보고서 문체의 글로 다듬는다. 호출은 services/llm.py 한 번.
  - 수치·작업 ID(W-n)·'[확인 필요]' 표시는 그대로 두게 한다.
  - 돌아온 글에 근거에 없는 작업 ID 가 있으면(지어냄) 그 글을 버리고 구역 전문을 쓴다(`grounded`).
  - 키가 없거나 호출이 실패해도 구역 전문이 초안이 된다 — 서비스는 LLM 없이 돈다.
판정에는 관여하지 않는다(AIR-04). 프레임워크 없이 SDK 직접 호출(2026-09-17).
"""

from __future__ import annotations

import datetime as dt
import re

from sqlalchemy.orm import Session

from app.db.access import Principal
from app.services import handover, llm
from app.services import report_sections as rs

SYSTEM = (
    "너는 용접 품질 관리 보고서를 쓰는 보조자다. 주어진 자료만으로 한국어 보고서 문체의 글을 쓴다. "
    "없는 사실·수치·작업 ID 를 보태지 않는다. 구역 제목과 순서, 모든 수치와 작업 ID(W-…), "
    "'[확인 필요]'·'[관리자 입력 필요]' 표시는 그대로 둔다. 판정이나 원인을 단정하지 않는다."
)
REPORT_KO = {
    "QUALITY": "품질 현황",
    "PERFORMANCE": "품질 목표 대비 실적",
    "CHANGE": "변동점 관리",
    "NONCONFORMANCE": "불량·부적합",
    "NOTICE": "부적합 통보서",
    "HANDOVER": "교대 인수인계",
}
_ID = re.compile(r"W-(\d+)|#(\d+)")


def grounded(text: str, allowed_ids: set[int]) -> bool:
    """글에 나온 작업 ID 가 전부 근거 안에 있는가. ID 가 없는 글은 통과."""
    for m in _ID.finditer(text):
        if int(m.group(1) or m.group(2)) not in allowed_ids:
            return False
    return True


def write_draft(report_type: str, sections: list[dict], allowed_ids: set[int]) -> str | None:
    """구역 전문 → LLM 글. 키 없음·실패·근거 밖 ID 면 None (부르는 쪽이 전문을 그대로 쓴다)."""
    text = rs.sections_text(sections)
    if report_type == "HANDOVER":
        ask = (
            "다음은 교대 인수인계 자료의 구역별 근거다. 다음 근무자가 바로 읽고 무엇부터 처리할지 알 수 있게 "
            "구역 순서대로 인수인계 글로 다듬어라. 미처리 작업은 하나도 빠뜨리지 마라.\n\n"
        )
    else:
        ask = (
            f"다음은 용접 품질 {REPORT_KO.get(report_type, report_type)} 보고서의 구역별 초안이다. "
            "문장만 자연스러운 보고서 문체로 다듬어라.\n\n"
        )
    out = llm.complete(ask + text, system=SYSTEM)
    if not out or not grounded(out, allowed_ids):
        return None
    return out


def draft_handover(
    db: Session,
    principal: Principal,
    language: str,
    *,
    period_from: dt.date | None,
    period_to: dt.date | None,
    process_id: int | None,
) -> tuple[list[dict], str, list[dict], dict]:
    """(구역, 초안 전문, 인용, params). 기간이 없으면 어제~오늘."""
    if period_from is None or period_to is None:
        d_from, d_to = handover.default_period()
        period_from, period_to = period_from or d_from, period_to or d_to
    data = handover.gather(
        db,
        principal,
        language,
        period_from=period_from,
        period_to=period_to,
        process_id=process_id,
    )
    sections = handover.build_sections(data)
    allowed = {r.inspection_id for r in data.rows} | {t.row.inspection_id for t in data.open_tasks}
    draft = write_draft("HANDOVER", sections, allowed) or rs.sections_text(sections)
    params = {
        "scope": data.place,
        "period_from": period_from.isoformat(),
        "period_to": period_to.isoformat(),
        "open_tasks": len(data.open_tasks),
        "actions": len(data.actions),
    }
    return sections, draft, handover.citations(data), params
