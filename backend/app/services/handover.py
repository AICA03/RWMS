"""인수인계 자료 — 근거 수집과 구역 8개 (FR-25 · S-08 · 11-03).

S-08 이 요구하는 항목을 전부 DB 에서 결정적으로 만든다: 기간·공정, 근무·조치 기록, 반복 결함,
효과 있었던 조치·성공률, 주의사항(현장 지식), 미처리 작업, 데이터 부족 항목.
LLM 은 여기 없다 — report_agent 가 이 구역 전문을 받아 글로 다듬는다(없으면 전문 그대로).

기간은 현장 날짜(양끝 포함). 미처리 작업은 기간과 무관하게 지금 열린 TASK 전부다 — 교대해도
실제 처리까지 승계된다(FR-25). 범위는 보고서와 같이 담당 공정 → 선택 공정 순으로 좁힌다.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.access import Principal, scope_inspections
from app.db.models import ActionRecord, Inspection, Knowhow, Process, Task
from app.services import memo_translation, similar_cases
from app.services import report_sections as rs
from app.services.similar_cases import EFFECTIVE_RESULTS, KnowhowHit, defect_name

RESULT_KO = {
    "NORMAL": "재검사 정상",
    "PARTIAL_IMPROVED": "재검사 부분 개선",
    "SAME": "재검사 동일",
    "OTHER_DEFECT": "재검사 다른 불량",
}
TASK_KO = {"NEW": "새 알림", "ACKNOWLEDGED": "확인됨"}
# 기본 기간: 어제 ~ 오늘 (교대 한 바퀴를 덮는다). 화면이 기간을 주면 그것을 쓴다
DEFAULT_DAYS = 1


@dataclass
class ActionInfo:
    action: ActionRecord
    row: rs.Row
    content: str  # 보는 사람 언어, 표시([판정:…]) 제거


@dataclass
class OpenTask:
    task: Task
    row: rs.Row
    last_action: str | None


@dataclass
class HandoverData:
    period_from: dt.date
    period_to: dt.date
    process_id: int | None
    place: str
    rows: list[rs.Row]
    actions: list[ActionInfo]
    open_tasks: list[OpenTask]
    knowhow: list[KnowhowHit]
    defect_counts: list[tuple[str, int, list[str]]] = field(
        default_factory=list
    )  # (코드, 건수, 공정들)


def default_period(today: dt.date | None = None) -> tuple[dt.date, dt.date]:
    today = today or dt.datetime.now(rs.KST).date()
    return today - dt.timedelta(days=DEFAULT_DAYS), today


def gather(
    db: Session,
    principal: Principal,
    language: str,
    *,
    period_from: dt.date,
    period_to: dt.date,
    process_id: int | None,
) -> HandoverData:
    rows = rs.load_rows(db, rs.period_stmt(principal, period_from, period_to, process_id), language)
    by_id = {r.inspection_id: r for r in rows}

    # 기간 안 조치 기록 전부 (보고서 Row 는 최근 1건만 들고 있다)
    actions: list[ActionInfo] = []
    if by_id:
        records = list(
            db.scalars(
                select(ActionRecord)
                .where(ActionRecord.inspection_id.in_(by_id))
                .order_by(ActionRecord.performed_at)
            )
        )
        shown = memo_translation.localize(db, records, language)
        actions = [
            ActionInfo(a, by_id[a.inspection_id], similar_cases.memo_text(shown[a.action_id][0]))
            for a in records
        ]

    # 열린 TASK — 기간 무관, 범위는 같다
    open_stmt = scope_inspections(
        select(Task, Inspection)
        .join(Inspection, Inspection.inspection_id == Task.inspection_id)
        .where(Task.completed_at.is_(None))
        .order_by(Task.created_at),
        principal,
    )
    if process_id is not None:
        open_stmt = open_stmt.where(Inspection.process_id == process_id)
    pairs = db.execute(open_stmt).all()
    open_rows = rs.load_rows(
        db,
        scope_inspections(
            select(Inspection).where(
                Inspection.inspection_id.in_([i.inspection_id for _, i in pairs] or [-1])
            ),
            principal,
        ),
        language,
    )
    open_by_id = {r.inspection_id: r for r in open_rows}
    open_tasks = [
        OpenTask(task, open_by_id[insp.inspection_id], open_by_id[insp.inspection_id].action)
        for task, insp in pairs
        if insp.inspection_id in open_by_id
    ]

    # 반복 결함 — 정상이 아닌 판정의 기준 초과 결함, 많은 순 (공정 표시)
    where: dict[str, set[str]] = defaultdict(set)
    counter: Counter[str] = Counter()
    for r in rows:
        if r.status == "NORMAL":
            continue
        for code in r.defects:
            counter[code] += 1
            where[code].add(r.place)
    defect_counts = [(code, n, sorted(where[code])) for code, n in counter.most_common()]

    # 주의사항 — 상위 결함으로 현장 지식 검색 (RAG)
    top_codes = [code for code, _, _ in defect_counts[:3]]
    knowhow = (
        similar_cases.find_knowhow(
            db, " ".join(defect_name(c) for c in top_codes), top_codes, limit=3
        )
        if top_codes
        else []
    )

    place = "전체"
    if process_id is not None:
        p = db.get(Process, process_id)
        if p is not None:
            place = f"{p.line_code}라인 {p.process_no}공정"
    return HandoverData(
        period_from, period_to, process_id, place, rows, actions, open_tasks, knowhow, defect_counts
    )


def _caution(k: Knowhow) -> str:
    return (k.conditions or {}).get("caution") or k.content


def build_sections(d: HandoverData) -> list[dict]:
    c = rs.counts(d.rows)
    tp = rs.top_processes(d.rows)
    all_ids = [r.inspection_id for r in d.rows]
    issue_ids = [r.inspection_id for r in d.rows if r.status != "NORMAL"]

    # 05 효과 — 결함별 (효과 있던 조치 / 그 결함 판정의 조치 전부)
    per_code_total: Counter[str] = Counter()
    per_code_ok: Counter[str] = Counter()
    example_ok: dict[str, str] = {}
    for a in d.actions:
        for code in a.row.defects:
            per_code_total[code] += 1
            if a.action.result_status in EFFECTIVE_RESULTS:
                per_code_ok[code] += 1
                example_ok.setdefault(code, a.content)
    effect_lines = []
    for code, total in per_code_total.most_common():
        ok = per_code_ok[code]
        line = f"{defect_name(code)}: {ok}/{total}건 ({ok / total * 100:.0f}%)"
        if code in example_ok:
            line += f" — 효과 있던 조치: {example_ok[code]}"
        effect_lines.append(line)

    # 08 데이터 부족
    no_result = [a for a in d.actions if a.action.result_status is None]
    acted = {a.row.inspection_id for a in d.actions}
    no_action = [r for r in d.rows if r.status != "NORMAL" and r.inspection_id not in acted]
    covered = {code for h in d.knowhow for code in (h.knowhow.defect_codes or [])}
    uncovered = [defect_name(code) for code, _, _ in d.defect_counts if code not in covered]
    gaps = []
    if no_result:
        gaps.append(
            f"재검사 결과가 없는 조치 {len(no_result)}건 ({', '.join(a.row.label for a in no_result[:8])})"
            " — 재검사 뒤 결과를 남겨야 성공률에 들어갑니다."
        )
    if no_action:
        gaps.append(
            f"조치 기록이 없는 결함·보류 {len(no_action)}건 ({', '.join(r.label for r in no_action[:8])})."
        )
    if uncovered:
        gaps.append(f"현장 지식이 없는 결함: {', '.join(uncovered)}.")

    return [
        {
            "title": "01 기간·범위",
            "text": f"기간 {d.period_from} ~ {d.period_to} · 범위 {d.place}. "
            f"판정 {c['total']}건, 조치 기록 {len(d.actions)}건, 미처리 작업 {len(d.open_tasks)}건입니다.",
            "evidence": all_ids[:8],
        },
        {
            "title": "02 근무 중 판정 요약",
            "text": f"정상 {c['ok']}건, 결함 {c['ng']}건, 판단 보류 {c['hold']}건 (결함률 {rs.rate_of(c):.1f}%, 보류는 결함에 넣지 않음)."
            + (
                " 공정별 결함률은 " + " / ".join(f"{p} {r:.1f}%" for p, r in tp) + " 입니다."
                if tp
                else ""
            ),
            "evidence": all_ids[:8],
        },
        {
            "title": "03 반복 결함",
            "text": (
                "\n".join(
                    f"{defect_name(code)} {n}건 ({', '.join(places)})"
                    + (" — 2건 이상 반복" if n >= 2 else "")
                    for code, n, places in d.defect_counts
                )
                if d.defect_counts
                else "기준을 넘은 결함이 없습니다."
            ),
            "evidence": issue_ids[:8],
        },
        {
            "title": "04 조치 기록",
            "text": (
                "\n".join(
                    f"{a.row.label} · {rs._kst(a.action.performed_at)} · {a.content or '(메모 없음)'}"
                    f" · {RESULT_KO.get(a.action.result_status, '재검사 결과 없음')}"
                    for a in d.actions
                )
                if d.actions
                else "기간 안에 저장된 조치 기록이 없습니다."
            ),
            "evidence": [a.row.inspection_id for a in d.actions][:8],
        },
        {
            "title": "05 효과 있었던 조치",
            "text": (
                "\n".join(effect_lines)
                if effect_lines
                else "조치 기록이 없거나 결함 판정에 달린 조치가 없어 성공률을 낼 수 없습니다."
            )
            + "\n(효과 = 재검사 결과가 정상 또는 부분 개선. 결과가 없는 조치는 분모에만 들어갑니다.)",
            "evidence": [a.row.inspection_id for a in d.actions if a.action.result_status][:8],
        },
        {
            "title": "06 주의사항",
            "text": (
                "\n".join(
                    f"「{h.knowhow.title or '(제목없음)'}」: {_caution(h.knowhow)}"
                    for h in d.knowhow
                )
                if d.knowhow
                else "이번 기간 결함과 관련된 현장 지식이 없습니다. 조치 경험을 현장 지식으로 남겨 주세요."
            ),
            "evidence": issue_ids[:8],
        },
        {
            "title": "07 미처리 작업",
            "text": (
                "\n".join(
                    f"{t.row.label} · {t.row.place} · {rs.STATUS_KO.get(t.row.status, t.row.status)}"
                    f" · {TASK_KO.get(t.task.status, t.task.status)}"
                    f" · 최근 조치: {similar_cases.memo_text(t.last_action or '') or '(없음)'}"
                    for t in d.open_tasks
                )
                if d.open_tasks
                else "미처리 작업이 없습니다."
            )
            + "\n(확인만 된 작업은 완료가 아닙니다 — 실제 처리까지 다음 근무자에게 승계됩니다.)",
            "evidence": [t.row.inspection_id for t in d.open_tasks][:8],
        },
        {
            "title": "08 데이터 부족 항목",
            "text": "\n".join(gaps) if gaps else "없음.",
            "evidence": [a.row.inspection_id for a in no_result][:8],
        },
    ]


def citations(d: HandoverData) -> list[dict]:
    ids = {r.inspection_id for r in d.rows} | {t.row.inspection_id for t in d.open_tasks}
    out = [
        {"source_type": "INSPECTION", "source_id": str(i), "inspection_id": i} for i in sorted(ids)
    ]
    out += [{"source_type": "KNOWHOW", "source_id": str(h.knowhow.knowhow_id)} for h in d.knowhow]
    return out
