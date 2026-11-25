"""보고서 구역 초안 — 최종 HTML(`reference-v43.html` 의 `buildSections`)을 서버 데이터로 옮긴 것 (10-21).

보고서 5종(품질 현황 · 목표 대비 실적 · 변동점 · 불량·부적합 · 부적합 통보서)의 구역 제목과 문장을
HTML 과 같게 만든다. 수치는 전부 DB 집계이고 LLM 은 끼지 않는다 — 문안 다듬기는
`report_agent.py` 가 한다. 판정 기준은 **확정 판정**(`services/final_status.py` — 마지막 조치의
`[판정:…]`·재검사 결과 반영, 없으면 모델 판정)이다. 통계 `basis=final`·화면 `r.st` 와 같은 규칙이라
보고서·통계 숫자가 맞는다 (11-10 결정 C — 전에는 모델 판정이라 통계와 달랐다).
"""

from __future__ import annotations

import datetime as dt
from collections import Counter
from dataclasses import dataclass, field

from sqlalchemy import Date, Select, cast, func, select
from sqlalchemy.orm import Session

from app.db.access import Principal, scope_inspections
from app.db.models import ActionRecord, Inspection, InspectionDefect, Knowhow, Process
from app.services import memo_translation, similar_cases
from app.services.final_status import final_status
from app.services.ml_bridge import DEFECT_NAMES
from app.services.similar_cases import DEFECT_KO

TZ = "Asia/Seoul"
KST = dt.timezone(dt.timedelta(hours=9))

# 화면 표기 — 결함 코드 → 한글. 검색(similar_cases)과 같은 표를 쓴다
STATUS_KO = {"NORMAL": "정상", "DEFECT": "결함", "HOLD": "판단 보류"}


@dataclass
class Row:
    """구역 문장을 만들 때 필요한 판정 한 건."""

    inspection_id: int
    status: str  # 확정 판정 (final_status — 조치 기록 반영, 없으면 모델 판정)
    inspected_at: dt.datetime
    place: str  # 공정 code "RH" | "LH" (11-10 까지는 "A라인 1공정")
    defects: list[str] = field(default_factory=list)  # 임계값을 넘은 결함 코드
    action: str | None = None  # 가장 최근 조치 내용

    @property
    def label(self) -> str:
        return f"W-{self.inspection_id}"

    @property
    def defect_names(self) -> list[str]:
        return [DEFECT_KO.get(c, DEFECT_NAMES.get(c, c)) for c in self.defects]


def local_day(column):
    return cast(func.timezone(TZ, column), Date)


def _place(p: Process) -> str:
    return p.code


def load_rows(db: Session, stmt: Select, language: str) -> list[Row]:
    """Inspection 을 고르는 select 를 받아 결함·조치를 붙인 Row 목록으로. 순서는 stmt 대로.

    조치 content 는 영어로 저장된다 (10-26 메모 다국어) — language(보고서를 만드는 사람 계정 언어)로 바꿔 붙인다.
    """
    last, final = final_status()
    pairs = db.execute(
        stmt.add_columns(Process, final)
        .join(Process, Process.process_id == Inspection.process_id)
        .outerjoin(last, last.c.inspection_id == Inspection.inspection_id)
    ).all()
    rows = [
        Row(
            inspection_id=i.inspection_id,
            status=s,
            inspected_at=i.inspected_at,
            place=_place(p),
        )
        for i, p, s in pairs
    ]
    ids = [r.inspection_id for r in rows]
    if not ids:
        return rows
    by_id = {r.inspection_id: r for r in rows}
    for iid, code in db.execute(
        select(InspectionDefect.inspection_id, InspectionDefect.defect_code)
        .where(
            InspectionDefect.inspection_id.in_(ids), InspectionDefect.is_over_threshold.is_(True)
        )
        .order_by(InspectionDefect.probability.desc())
    ):
        by_id[iid].defects.append(code)
    latest: dict[int, ActionRecord] = {}
    for a in db.scalars(
        select(ActionRecord)
        .where(ActionRecord.inspection_id.in_(ids))
        .order_by(ActionRecord.performed_at.desc())
    ):
        latest.setdefault(a.inspection_id, a)
    shown = memo_translation.localize(db, list(latest.values()), language)
    for iid, a in latest.items():
        by_id[iid].action = shown[a.action_id][0]
    return rows


def period_stmt(
    principal: Principal,
    period_from: dt.date | None,
    period_to: dt.date | None,
    process_id: int | None,
) -> Select:
    """기간(현장 날짜, 양끝 포함)·공정 범위의 판정. 담당 범위가 먼저 걸린다."""
    stmt = scope_inspections(select(Inspection), principal).order_by(Inspection.inspected_at)
    day = local_day(Inspection.inspected_at)
    if period_from is not None:
        stmt = stmt.where(day >= period_from)
    if period_to is not None:
        stmt = stmt.where(day <= period_to)
    if process_id is not None:
        stmt = stmt.where(Inspection.process_id == process_id)
    return stmt


def ids_stmt(principal: Principal, inspection_ids: list[int]) -> Select:
    return (
        scope_inspections(select(Inspection), principal)
        .where(Inspection.inspection_id.in_(inspection_ids))
        .order_by(Inspection.inspected_at)
    )


def change_rows(
    db: Session,
    principal: Principal,
    change_at: dt.datetime,
    process_id: int | None,
    language: str,
) -> tuple[list[Row], list[Row]]:
    """변경 시점 앞 10건 · 뒤 10건 (HTML 의 changeSplit)."""
    base = scope_inspections(select(Inspection), principal)
    if process_id is not None:
        base = base.where(Inspection.process_id == process_id)
    before = (
        base.where(Inspection.inspected_at < change_at)
        .order_by(Inspection.inspected_at.desc())
        .limit(10)
    )
    after = (
        base.where(Inspection.inspected_at >= change_at).order_by(Inspection.inspected_at).limit(10)
    )
    return list(reversed(load_rows(db, before, language))), load_rows(db, after, language)


# ── HTML buildSections 의 보조 함수들 ─────────────────────────────


def counts(rows: list[Row]) -> dict:
    c = Counter(r.status for r in rows)
    return {
        "total": len(rows),
        "ok": c.get("NORMAL", 0),
        "ng": c.get("DEFECT", 0),
        "hold": c.get("HOLD", 0),
    }


def rate_of(c: dict) -> float:
    return c["ng"] / c["total"] * 100 if c["total"] else 0.0


def _action_status(r: Row) -> str:
    """판정 처리 상태 — 목록 필터 `action_status` 와 같은 말(wait · auto · more · done)."""
    if r.action is None:
        return "auto" if r.status == "NORMAL" else "wait"
    return "more" if r.status == "HOLD" else "done"


def snapshot_of(rows: list[Row]) -> dict:
    """보고서를 만든 순간의 값 (11-24, 프론트 요청). `report.params["snapshot"]` 에 남긴다.

    본문은 만든 순간의 확정 판정으로 쓰이는데 화면 그래프는 지금 판정으로 다시 그려서, 그 사이 판정이 바뀌면
    둘이 어긋났다(R-28: 본문 결함 258건 · 그래프 259건). 건수는 본문과 같은 `counts` · `rate_of` 에서 나오고,
    `rows` 는 판정마다의 값이라 화면이 공정별 · 날짜별 · 결함 종류별 그래프를 같은 기준으로 다시 그릴 수 있다.
    """
    c = counts(rows)
    return {
        "total": c["total"],
        "normal": c["ok"],
        "defect": c["ng"],
        "hold": c["hold"],
        "defect_rate": round(rate_of(c), 1),
        "rows": [
            {
                "inspection_id": r.inspection_id,
                "status": r.status,
                "date": r.inspected_at.astimezone(KST).date().isoformat(),
                "side": r.place,
                "defects": list(r.defects),
                "action_status": _action_status(r),
            }
            for r in rows
        ],
    }


def top_defects(rows: list[Row], limit: int = 5) -> list[tuple[str, int]]:
    """결함 판정 중 임계값을 넘은 결함 종류별 건수 (HTML: st==='ng' && p>=80)."""
    cnt = Counter(code for r in rows if r.status == "DEFECT" for code in r.defects)
    return [(DEFECT_KO.get(c, c), n) for c, n in cnt.most_common(limit)]


def top_processes(rows: list[Row], limit: int = 4) -> list[tuple[str, float]]:
    out = []
    for place in sorted({r.place for r in rows}):
        c = counts([r for r in rows if r.place == place])
        out.append((place, rate_of(c)))
    return sorted(out, key=lambda x: -x[1])[:limit]


def relevant_knowhow(db: Session, rows: list[Row], limit: int = 5) -> list[Knowhow]:
    """보고서 근거로 붙일 현장 지식 — 결함 코드 1차 필터 뒤 임베딩 유사도 순 (11-03, RAG).
    임베딩 모델이 없으면 코드 필터 + 최신순(similar_cases.find_knowhow 가 알아서 내려간다).
    코드가 겹치는 글만 — 다른 결함의 글로 채우지 않는다 (성우 리뷰 5)."""
    codes = sorted({code for r in rows for code in r.defects})
    if not codes:
        return []
    query = " ".join(similar_cases.defect_name(c) for c in codes)
    return [h.knowhow for h in similar_cases.find_knowhow(db, query, codes, limit, fill=False)]


def _kst(t: dt.datetime) -> str:
    return t.astimezone(KST).strftime("%Y-%m-%d %H:%M")


def _knowhow_action(k: Knowhow, language: str | None = None) -> str:
    """재발방지 대책 문구 — 보는 사람 언어 번역이 있으면 그것 (성우 리뷰 11)."""
    return similar_cases.localized(k, "caution", language) or similar_cases.localized(
        k, "content", language
    )


def _defects_text(r: Row) -> str:
    """판정 한 건의 결함 이름. 확정 판정이 정상이면 모델이 낸 결함 이름을 붙이지 않는다 —
    정상으로 고친 건이 「정상 · 기공」으로 나왔다 (11-25 점검 1-3)."""
    return (", ".join(r.defect_names) if r.status != "NORMAL" else "") or "-"


def _reps_line(reps: list[Row]) -> str:
    """관리자가 고른 대표 불량 사례 한 줄 (11-25 점검 1-1 — params 에만 남고 초안에는 없었다)."""
    return "대표 불량 사례: " + " / ".join(
        f"{r.label} ({r.place} · {STATUS_KO.get(r.status, r.status)} · {_defects_text(r)})"
        for r in reps
    )


def build_sections(
    report_type: str,
    rows: list[Row],
    db: Session,
    *,
    period_from: dt.date | None = None,
    period_to: dt.date | None = None,
    place: str = "전체",
    target_rate: float | None = None,
    change_at: dt.datetime | None = None,
    change_note: str = "",
    before: list[Row] | None = None,
    after: list[Row] | None = None,
    writer: str = "관리자",
    language: str | None = None,
    knowhow: list[Knowhow] | None = None,
    reps: list[Row] | None = None,
) -> list[dict]:
    """최종 HTML 의 buildSections 와 같은 구역 목록. 문장도 같게 둔다.
    `knowhow` 를 주면 다시 검색하지 않는다 — 인용(citations)과 한 번만 검색 (성우 리뷰 14).
    `reps` 는 정기 보고서(품질 현황 · 실적)에서 고른 대표 불량 사례 — 결함을 다루는 구역 끝에 한 줄로 붙인다."""
    c = counts(rows)
    rate = rate_of(c)
    td = top_defects(rows)
    tp = top_processes(rows)
    issues = [r for r in rows if r.status != "NORMAL"]
    actions = [r for r in rows if r.action]
    ks = relevant_knowhow(db, rows) if knowhow is None else knowhow
    base = [r.inspection_id for r in rows[:8]]
    issue_ids = [r.inspection_id for r in issues[:8]]
    reps = reps or []
    reps_text = "\n" + _reps_line(reps) if reps else ""
    reps_ids = list(dict.fromkeys([r.inspection_id for r in reps] + issue_ids))

    if report_type == "QUALITY":
        return [
            {
                "title": "01 품질 현황 요약",
                "text": f"선택 기간 작업 {c['total']}건 중 정상 {c['ok']}건, 결함 {c['ng']}건, 판단 보류 {c['hold']}건입니다. "
                f"결함률은 {rate:.1f}%이며 판단 보류는 결함 건수에 포함하지 않았습니다.",
                "evidence": base,
            },
            {
                "title": "02 주요 결함 및 공정 현황",
                "text": (
                    "주요 결함은 " + ", ".join(f"{n} {k}건" for n, k in td) + "입니다."
                    if td
                    else "표시 기준을 초과한 결함이 없습니다."
                )
                + "\n"
                + (
                    "공정별로는 "
                    + " / ".join(f"{p} 결함률 {r:.1f}%" for p, r in tp)
                    + " 순으로 확인됩니다."
                    if tp
                    else "공정별 비교 대상이 없습니다."
                )
                + reps_text,
                "evidence": reps_ids,
            },
            {
                "title": "03 기간별 품질 추세",
                "text": f"선택 기간 {period_from or '전체'} ~ {period_to or '전체'}의 누적 판정 이력을 기준으로 작성했습니다. "
                f"결함 {c['ng']}건과 판단 보류 {c['hold']}건의 발생 시점과 공정 분포를 함께 확인할 필요가 있습니다.",
                "evidence": base,
            },
            {
                "title": "04 주요 변화 및 검토 의견",
                "text": (
                    f"{td[0][0]} 발생이 가장 많이 확인되어 해당 결함이 집중된 공정과 작업 조건을 우선 검토하는 것이 필요합니다."
                    if td
                    else "특이 결함 증가는 확인되지 않았습니다."
                )
                + f" 판단 보류 {c['hold']}건은 최종 판단이 필요한 항목입니다.",
                "evidence": issue_ids,
            },
        ]

    if report_type == "PERFORMANCE":
        if target_rate is None:
            judge = "목표값이 입력되지 않아 목표 대비 평가는 [확인 필요]입니다."
        elif rate <= target_rate:
            judge = f"실적 불량률 {rate:.1f}%로 목표 {target_rate:g}% 이내입니다."
        else:
            judge = f"실적 불량률 {rate:.1f}%로 목표 {target_rate:g}%보다 {rate - target_rate:.1f}%p 높습니다."
        return [
            {
                "title": "01 공정 불량률 목표·실적",
                "text": f"{judge}\n선택 기간 전체 {c['total']}건, 결함 {c['ng']}건, 판단 보류 {c['hold']}건입니다.",
                "evidence": base,
            },
            {
                "title": "02 고객 품질 불만",
                "text": "현재 서비스 데이터에는 고객 품질 불만 기록이 연결되어 있지 않아 [확인 필요]입니다. "
                "실제 운영 시 외부 품질 이슈 또는 고객 불만 데이터를 입력해 보완합니다.",
                "evidence": [],
            },
            {
                "title": "03 당기 문제점·대응 계획",
                "text": (
                    f"당기 주요 문제는 {td[0][0]} {td[0][1]}건입니다."
                    if td
                    else "당기 주요 결함 집중 현상은 확인되지 않았습니다."
                )
                + " "
                + (
                    f"관련 현장 지식 「{similar_cases.localized(ks[0], 'title', language) or '(제목없음)'}」을 참고해 작업 조건과 조치 경험을 검토할 수 있습니다."
                    if ks
                    else "관련 현장 지식이 충분하지 않습니다."
                )
                + reps_text,
                "evidence": reps_ids,
            },
            {
                "title": "04 전기 대응 실적",
                "text": f"현재 선택 기간에 조치 기록이 있는 작업은 {len(actions)}건입니다. 전기 대비 완료 실적은 별도 기간 비교 데이터가 없어 [확인 필요]입니다.",
                "evidence": [r.inspection_id for r in actions[:8]],
            },
        ]

    if report_type == "CHANGE":
        before = before or []
        after = after or []
        b, a = counts(before), counts(after)
        br, ar = rate_of(b), rate_of(a)
        diff = ar - br

        def top2(rr: list[Row]) -> str:
            return ", ".join(f"{n} {k}건" for n, k in top_defects(rr, 2)) or "없음"

        table = "\n".join(
            [
                f"항목 | 변경 전 {b['total']}건 | 변경 후 {a['total']}건",
                f"정상 | {b['ok']}건 | {a['ok']}건",
                f"결함 | {b['ng']}건 | {a['ng']}건",
                f"판단 보류 | {b['hold']}건 | {a['hold']}건",
                f"불량률 | {br:.1f}% | {ar:.1f}%",
                f"주요 결함 | {top2(before)} | {top2(after)}",
            ]
        )
        if abs(diff) < 0.05:
            opinion = "변경 전후 불량률 차이가 없습니다. 변경 후 판단 보류 건만 추가로 확인합니다."
        elif diff > 0:
            opinion = f"변경 후 불량률이 {diff:.1f}%p 높아졌습니다. 이번 변경과 결함 증가의 관련성을 담당자가 확인해야 합니다. 시스템은 원인을 확정하지 않습니다."
        else:
            opinion = f"변경 후 불량률이 {-diff:.1f}%p 낮아졌습니다. 같은 변경을 다른 공정에 적용할지 검토할 수 있습니다."
        return [
            {
                "title": "01 변동 내용",
                "text": f"변경 내용: {change_note or '[확인 필요]'}\n변경 시점: {_kst(change_at) if change_at else '[확인 필요]'}\n"
                f"비교 범위: {place} · 변경 전 {b['total']}건 / 변경 후 {a['total']}건",
                "evidence": [],
            },
            {
                "title": "02 변경 전후 비교",
                "text": f"변경 전 불량률 {br:.1f}%, 변경 후 불량률 {ar:.1f}%입니다. (판단 보류는 결함에 포함하지 않음)\n{table}",
                "evidence": [r.inspection_id for r in before + after],
            },
            {
                "title": "03 검토 의견",
                "text": opinion,
                "evidence": [r.inspection_id for r in after if r.status != "NORMAL"],
            },
        ]

    if report_type == "NONCONFORMANCE":
        ids = ", ".join(r.label for r in rows)
        places = ", ".join(sorted({r.place for r in rows}))
        defect_text = ", ".join(f"{n} {k}건" for n, k in td) or ", ".join(
            dict.fromkeys(n for r in issues for n in r.defect_names)
        )
        return [
            {
                "title": "01 부적합 대상 및 발생 내용",
                "text": f"대상 작업은 {ids}이며, {places}에서 발생했습니다. 주요 판정은 {defect_text or '확인 필요'}입니다.",
                "evidence": base,
            },
            {
                "title": "02 판정 결과 및 발생 현황",
                "text": f"선택 작업 {c['total']}건 중 결함 {c['ng']}건, 판단 보류 {c['hold']}건, 정상 {c['ok']}건입니다. "
                "선택된 각 작업의 모델 판정과 확률을 근거로 현황을 정리했습니다.",
                "evidence": base,
            },
            {
                "title": "03 원인 분석",
                "text": (
                    f"{td[0][0]}이 주요 결함으로 확인됩니다."
                    if td
                    else "주요 결함을 특정하기 어렵습니다."
                )
                + " 시스템은 원인을 확정하지 않으며, 과거 조치 기록과 현장 지식을 바탕으로 작업 조건·토치 상태·가스 조건 등 원인 후보를 작업자가 검토해야 합니다."
                + (
                    " 관련 현장 지식: "
                    + " / ".join(
                        similar_cases.localized(k, "title", language) or "(제목없음)" for k in ks
                    )
                    if ks
                    else ""
                ),
                "evidence": issue_ids,
            },
            {
                "title": "04 시정조치 및 처리방안",
                "text": "\n".join(f"{r.label}: {r.action}" for r in actions)
                if actions
                else "선택 작업에 저장된 조치 내용이 없습니다. 실제 조치를 수행한 뒤 조치 기록을 남겨 주세요.",
                "evidence": [r.inspection_id for r in actions],
            },
            {
                "title": "05 재발방지 대책",
                "text": "\n".join(
                    f"{similar_cases.localized(k, 'title', language) or '(제목없음)'}: "
                    f"{_knowhow_action(k, language)}"
                    for k in ks
                )
                if ks
                else "연결된 현장 지식이 부족합니다. 이번 작업에서 확인된 조건과 조치 경험을 현장 지식으로 축적하는 것을 권장합니다.",
                "evidence": issue_ids,
            },
            {
                "title": "06 조치 확인 및 처리 현황",
                "text": f"선택 작업 중 조치 기록이 있는 건은 {len(actions)}건, 아직 조치 기록이 없는 건은 {len(rows) - len(actions)}건입니다. "
                "조치 기록이 저장된 작업은 현재 서비스 기준으로 처리 완료로 봅니다.",
                "evidence": base,
            },
        ]

    if report_type == "NOTICE":
        return [
            {
                "title": "01 수신·발신 정보",
                "text": f"발신: 품질관리 담당자 {writer}\n수신 업체·담당자: [확인 필요]",
                "evidence": [],
            },
            {
                "title": "02 발생 일자·장소",
                "text": "\n".join(f"{r.label} · {_kst(r.inspected_at)} · {r.place}" for r in rows),
                "evidence": base,
            },
            {
                "title": "03 불량 내용·대상 목록",
                "text": "\n".join(
                    f"{r.label}: {STATUS_KO.get(r.status, r.status)} · {_defects_text(r)}"
                    for r in rows
                ),
                "evidence": base,
            },
            {
                "title": "04 수량·손실금액",
                "text": f"대상 작업 {len(rows)}건입니다. 실제 불량 제품 수량과 손실금액은 서비스 판정 건수만으로 확정할 수 없어 [확인 필요]입니다.",
                "evidence": base,
            },
            {
                "title": "05 요구사항·회신 기한",
                "text": "요청 조치: [관리자 입력 필요]\n회신 기한: [관리자 입력 필요]\n통보 대상과 요구사항을 확인한 뒤 확정해 주세요.",
                "evidence": [],
            },
        ]
    return []


def sections_text(sections: list[dict]) -> str:
    """구역 목록을 초안 전문으로 — 프론트는 이 전문을 한 칸에서 고친다 (API_REQUESTS.md 2절)."""
    return "\n\n".join(f"{s['title']}\n{s['text']}" for s in sections)


def citations_of(rows: list[Row], knowhow: list[Knowhow]) -> list[dict]:
    """근거. INSPECTION 에는 inspection_id 를 숫자로도 넣는다 — 프론트가 작업 상세 링크를 건다."""
    return [
        {
            "source_type": "INSPECTION",
            "source_id": str(r.inspection_id),
            "inspection_id": r.inspection_id,
        }
        for r in rows
    ] + [{"source_type": "KNOWHOW", "source_id": str(k.knowhow_id)} for k in knowhow]
