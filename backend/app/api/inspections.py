"""판정 생성·조회(FR-02·03·14), 심각도 입력(FR-04), 조치기록(FR-06).

이미지 채널만 다룬다 — 오디오·센서는 아직 없다(`audio_missing`·
`sensor_missing`이 항상 True). ml 연결은 지금 더미다
(`app/services/ml_bridge.py` 참고, backend가 아직 ML 의존성을 안 씀).
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import String, cast, exists, false, func, select

from app.api.deps import CurrentUser, DbDep, current_user, require_demo_manager
from app.api.samples import image_urls
from app.api.stats import local_date
from app.db.access import require_process, scope_inspections
from app.db.models import ActionRecord, Inspection, InspectionDefect, Task, WeldSample
from app.schemas.inspections import (
    ActionCreate,
    ActionOut,
    BeadOut,
    DefectProbabilityOut,
    InspectionCreate,
    InspectionOut,
    SeverityUpdate,
    SimilarActionOut,
    SimilarKnowhowOut,
    SimilarOut,
)
from app.services import defect_thresholds, memo_translation, part_side, similar_cases, translate
from app.services.final_status import final_status
from app.services.inspections import judge_sample
from app.services.languages import STORAGE_LANGUAGE
from app.services.ml_bridge import DEFECT_NAMES

router = APIRouter(prefix="/api/inspections", tags=["inspections"])

# `GET /api/inspections?ids=` 가 한 번에 받는 판정 수 (프론트가 200개씩 끊어 보낸다)
MAX_IDS = 200


def _photo_of(inspection: Inspection, sample: WeldSample | None) -> list[str]:
    """근거 사진 주소. 세트 판정이면 비드 순서대로 전부, 단일 사진 판정이면 그 1장. 없으면 빈 목록."""
    if sample is None:
        return []
    urls = image_urls(sample)
    if inspection.beads:
        return [urls[b["image_no"]] for b in inspection.beads if 0 <= b["image_no"] < len(urls)]
    if inspection.image_no is None:
        return []
    return [urls[inspection.image_no]] if 0 <= inspection.image_no < len(urls) else []


def _beads_of(
    inspection: Inspection,
    sample: WeldSample | None,
    over_only: bool = False,
    cuts: dict[str, float] | None = None,
) -> list[BeadOut]:
    urls = image_urls(sample) if sample is not None else []
    cuts = cuts or {}
    return [
        BeadOut(
            bead_no=b["bead_no"],
            image_url=urls[b["image_no"]] if 0 <= b["image_no"] < len(urls) else None,
            status=b["status"],
            image_score=b["image_score"],
            defects=[
                DefectProbabilityOut(
                    defect_code=d["defect_code"],
                    name=DEFECT_NAMES.get(d["defect_code"], d["defect_code"]),
                    probability=d["probability"],
                    is_over_threshold=d["is_over_threshold"],
                    threshold=cuts.get(d["defect_code"]),
                )
                for d in b["defects"]
                if not over_only or d["is_over_threshold"]
            ],
        )
        for b in (inspection.beads or [])
    ]


def _to_out(
    inspection: Inspection,
    defects: list[InspectionDefect],
    sample: WeldSample | None,
    codes: dict[int, str],
    stub_note: str | None = None,
    actions: list[ActionOut] | None = None,
    over_only: bool = False,
    thresholds: dict[int, dict[str, float]] | None = None,
) -> InspectionOut:
    """`over_only` 면 기준을 넘은 결함만 싣는다 (목록의 `compact=true`).
    `thresholds` 는 공정 → 코드별 기준(defect_thresholds.thresholds_for) — 결함마다 `threshold` 로 실린다."""
    cuts = (thresholds or {}).get(inspection.process_id, {})
    return InspectionOut(
        inspection_id=inspection.inspection_id,
        sample_id=inspection.sample_id,
        process_id=inspection.process_id,
        side=codes.get(inspection.process_id, "?"),
        status=inspection.status,
        threshold=float(inspection.threshold) if inspection.threshold is not None else None,
        is_conflict=inspection.is_conflict,
        inspected_at=inspection.inspected_at,
        image_no=inspection.image_no,
        image_score=float(inspection.image_score) if inspection.image_score is not None else None,
        image_missing=inspection.image_missing,
        audio_score=float(inspection.audio_score) if inspection.audio_score is not None else None,
        audio_missing=inspection.audio_missing,
        sensor_score=float(inspection.sensor_score)
        if inspection.sensor_score is not None
        else None,
        sensor_missing=inspection.sensor_missing,
        severity_grade=inspection.severity_grade,
        severity_note=inspection.severity_note,
        defects=[
            DefectProbabilityOut(
                defect_code=d.defect_code,
                name=DEFECT_NAMES.get(d.defect_code, d.defect_code),
                probability=float(d.probability),
                is_over_threshold=d.is_over_threshold,
                threshold=cuts.get(d.defect_code),
            )
            for d in defects
            if not over_only or d.is_over_threshold
        ],
        image_urls=_photo_of(inspection, sample),
        beads=_beads_of(inspection, sample, over_only, cuts),
        stub_note=stub_note,
        actions=actions or [],
    )


def _actions_out(db: DbDep, actions: list[ActionRecord], language: str) -> list[ActionOut]:
    """조치 기록을 보는 사람 언어로 (10-26). 순서는 받은 그대로."""
    shown = memo_translation.localize(db, actions, language)
    return [
        ActionOut(
            action_id=a.action_id,
            inspection_id=a.inspection_id,
            content=shown[a.action_id][0],
            content_language=shown[a.action_id][1],
            source_language=a.source_language,
            result_status=a.result_status,
            performed_by=a.performed_by,
            performed_at=a.performed_at,
        )
        for a in actions
    ]


@router.post("", response_model=InspectionOut, status_code=status.HTTP_201_CREATED)
def create_inspection(
    payload: InspectionCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(require_demo_manager)],
) -> InspectionOut:
    """판정 생성. 공정은 샘플의 부품 side(RH·LH)로 서버가 정한다 (11-10, 소민 14절 R2) — 현장 샘플은
    `process_id` 를 무시하고, 표에 없는 부품은 422. 생성은 시연 환경의 관리자만이다(`require_demo_manager`)."""
    sample = db.get(WeldSample, payload.sample_id)
    if sample is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "샘플을 찾을 수 없습니다")
    try:
        process_id = part_side.process_id_for(db, sample.sample_id, payload.process_id)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e)) from e
    require_process(who.principal, process_id)

    try:
        judged = judge_sample(db, sample, process_id)  # 세트 판정 (image_no 무시, 10-30)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
    return _to_out(
        judged.inspection,
        judged.defects,
        sample,
        part_side.process_codes(db),
        stub_note=judged.note,
        thresholds=defect_thresholds.thresholds_for(db, [process_id]),
    )


@router.get("", response_model=list[InspectionOut])
def list_inspections(
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
    response: Response,
    limit: int = 50,
    offset: int = 0,
    since_id: int | None = None,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    status_: Annotated[str | None, Query(alias="status", pattern="^(NORMAL|DEFECT|HOLD)$")] = None,
    defect_code: Annotated[str | None, Query(pattern="^C(0[1-9]|1[01])$")] = None,
    process_id: int | None = None,
    final_judge: Annotated[str | None, Query(pattern="^(NORMAL|DEFECT|HOLD|NONE)$")] = None,
    action_status: Annotated[str | None, Query(pattern="^(wait|auto|more|done)$")] = None,
    code: Annotated[str | None, Query(max_length=20)] = None,
    ids_: Annotated[str | None, Query(alias="ids", pattern=r"^\d{1,18}(,\d{1,18})*$")] = None,
    compact: bool = False,
) -> list[InspectionOut]:
    """목록 (FR-14). 기간·상태·결함 유형·공정(RH·LH)·확정 판정·처리 상태·작업 ID 로 거르고
    페이지로 자른다. 전체 건수는 `X-Total-Count` 헤더. `since_id` 를 주면 그 뒤에 생긴 판정만
    오래된 순으로 — 화면이 새 판정을 받아 가는 폴링용.

    11-05 소민 요청 A2(이력 화면이 전부 받아 브라우저에서 거르던 것을 서버로). `line_code` 는 11-10
    공정 RH/LH 전환(14절 R7)으로 없앴다 — `process_id` 가 곧 좌우다. 값의 뜻은 화면
    (`result-model.ts` actOf · HistoryPage 판정 필터)과 같다:
    - `final_judge` — 마지막 조치의 `[판정:…]` 기준. NORMAL(조치 없는 정상 자동 건 포함) ·
      DEFECT · HOLD(추가 검사 필요) · NONE(조치 없는 결함·보류 = 판정 전)
    - `action_status` — wait(조치 없는 결함·보류 = 판정 대기) · auto(조치 없는 정상 = 자동 완료) ·
      more(추가 검사) · done(그 밖의 조치 있음 = 조치 완료)
    - `code` — 작업 ID 부분 일치. `W-12`·`w12`·`12` 전부 같은 뜻(숫자만 본다)

    `ids=1,2,3` 을 주면 그 판정들만 한 번에 (11-12 소민 요청 — 작업 목록 화면이 상세를 한 건씩 80여 번
    불러 서버가 멈췄다). 최대 200개, 넘으면 422. `limit` 기본 50 에 잘리지 않는다. 없는 id 와 담당 공정
    밖 id 는 오류 없이 빠진다. 순서는 다른 목록과 같이 최신순.

    `compact=true` 면 기준을 넘지 않은 결함 확률 행을 뺀다 (11-23) — 판정의 `defects` 와 비드마다의
    `defects` 둘 다. 화면들이 최근 1,000건을 통째로 받는데 한 쪽(200건) 1.45MB 의 4분의 3이 비드별 확률이었다.
    그 밖의 값은 같다. 확률 전부가 필요하면 상세(`/{id}`)나 `compact` 없는 조회를 쓴다."""
    stmt = scope_inspections(select(Inspection), who.principal)
    day = local_date(Inspection.inspected_at)
    if date_from is not None:
        stmt = stmt.where(day >= date_from)
    if date_to is not None:
        stmt = stmt.where(day <= date_to)
    if status_ is not None:
        stmt = stmt.where(Inspection.status == status_)
    if process_id is not None:
        stmt = stmt.where(Inspection.process_id == process_id)
    if ids_ is not None:
        wanted = {int(x) for x in ids_.split(",")}
        if len(wanted) > MAX_IDS:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"ids 는 한 번에 {MAX_IDS}개까지입니다"
            )
        stmt = stmt.where(Inspection.inspection_id.in_(wanted))
        limit = MAX_IDS
    if code is not None:
        digits = code.strip().upper().removeprefix("W-").removeprefix("W")
        if digits:
            if not digits.isdigit():
                stmt = stmt.where(false())
            else:
                stmt = stmt.where(cast(Inspection.inspection_id, String).like(f"%{digits}%"))
    if final_judge is not None or action_status is not None:
        last, final = final_status()  # 통계 `basis=final` 과 같은 규칙 (한 곳)
        stmt = stmt.outerjoin(last, last.c.inspection_id == Inspection.inspection_id)
        has_action = last.c.inspection_id.is_not(None)
        if final_judge == "NONE":
            stmt = stmt.where(~has_action, Inspection.status != "NORMAL")
        elif final_judge == "NORMAL":
            stmt = stmt.where(final == "NORMAL")
        elif final_judge is not None:
            stmt = stmt.where(has_action, final == final_judge)
        if action_status == "wait":
            stmt = stmt.where(~has_action, Inspection.status != "NORMAL")
        elif action_status == "auto":
            stmt = stmt.where(~has_action, Inspection.status == "NORMAL")
        elif action_status == "more":
            stmt = stmt.where(has_action, final == "HOLD")
        elif action_status == "done":
            stmt = stmt.where(has_action, final != "HOLD")
    if defect_code is not None:
        # 결함 유형 필터는 inspection_defect 를 EXISTS 로 탄다 (설계서 6장)
        stmt = stmt.where(
            exists().where(
                InspectionDefect.inspection_id == Inspection.inspection_id,
                InspectionDefect.defect_code == defect_code,
                InspectionDefect.is_over_threshold.is_(True),
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    response.headers["X-Total-Count"] = str(total or 0)
    if since_id is not None:
        stmt = stmt.where(Inspection.inspection_id > since_id).order_by(Inspection.inspection_id)
    else:
        stmt = stmt.order_by(Inspection.inspected_at.desc())
    stmt = stmt.offset(offset).limit(min(limit, 200))
    inspections = list(db.scalars(stmt))
    if not inspections:
        return []

    ids = [i.inspection_id for i in inspections]
    defects = list(
        db.scalars(select(InspectionDefect).where(InspectionDefect.inspection_id.in_(ids)))
    )
    by_inspection: dict[int, list[InspectionDefect]] = {}
    for d in defects:
        by_inspection.setdefault(d.inspection_id, []).append(d)
    samples = {
        smp.sample_id: smp
        for smp in db.scalars(
            select(WeldSample).where(WeldSample.sample_id.in_({i.sample_id for i in inspections}))
        )
    }
    all_actions = list(
        db.scalars(
            select(ActionRecord)
            .where(ActionRecord.inspection_id.in_(ids))
            .order_by(ActionRecord.performed_at)
        )
    )
    # 번역은 목록 전체를 한 번에 — 저장된 번역은 한 번의 질의로, 없는 것만 묶어서 번역한다
    actions_by: dict[int, list[ActionOut]] = {}
    for a in _actions_out(db, all_actions, who.language):
        actions_by.setdefault(a.inspection_id, []).append(a)
    codes = part_side.process_codes(db)
    thresholds = defect_thresholds.thresholds_for(db, {i.process_id for i in inspections})

    return [
        _to_out(
            i,
            by_inspection.get(i.inspection_id, []),
            samples.get(i.sample_id),
            codes,
            actions=actions_by.get(i.inspection_id),
            over_only=compact,
            thresholds=thresholds,
        )
        for i in inspections
    ]


@router.get("/{inspection_id}", response_model=InspectionOut)
def get_inspection(
    inspection_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> InspectionOut:
    stmt = scope_inspections(
        select(Inspection).where(Inspection.inspection_id == inspection_id), who.principal
    )
    inspection = db.scalar(stmt)
    if inspection is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "판정을 찾을 수 없거나 담당 공정 밖입니다")

    defects = list(
        db.scalars(select(InspectionDefect).where(InspectionDefect.inspection_id == inspection_id))
    )
    actions = list(
        db.scalars(
            select(ActionRecord)
            .where(ActionRecord.inspection_id == inspection_id)
            .order_by(ActionRecord.performed_at)
        )
    )
    return _to_out(
        inspection,
        defects,
        db.get(WeldSample, inspection.sample_id),
        part_side.process_codes(db),
        actions=_actions_out(db, actions, who.language),
        thresholds=defect_thresholds.thresholds_for(db, [inspection.process_id]),
    )


@router.get("/{inspection_id}/similar", response_model=SimilarOut)
def similar_cases_of(
    inspection_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
    limit: int = Query(default=3, ge=1, le=10),
) -> SimilarOut:
    """유사 사례·과거 조치 (FR-09, 11-03). 담당 범위는 판정 조회와 같다. 현장 지식(공유)은 전 공정에서
    찾고, 과거 조치(다른 판정의 메모)는 담당 공정 안에서만 찾는다 (NFR-13 · US-17, 11-10 결정 A)."""
    stmt = scope_inspections(
        select(Inspection).where(Inspection.inspection_id == inspection_id), who.principal
    )
    inspection = db.scalar(stmt)
    if inspection is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "판정을 찾을 수 없거나 담당 공정 밖입니다")
    codes = sorted(
        db.scalars(
            select(InspectionDefect.defect_code).where(
                InspectionDefect.inspection_id == inspection_id,
                InspectionDefect.is_over_threshold.is_(True),
            )
        )
    )
    latest = db.scalar(
        select(ActionRecord.content)
        .where(ActionRecord.inspection_id == inspection_id)
        .order_by(ActionRecord.performed_at.desc())
        .limit(1)
    )
    language = who.language
    knowhow = (
        similar_cases.find_knowhow(db, similar_cases.query_text_for(codes, latest), codes, limit)
        if codes
        else []
    )
    actions = similar_cases.past_actions(
        db,
        codes,
        language,
        who.principal,
        exclude_inspection_id=inspection_id,
        limit=limit,
    )

    def localized(k, field: str) -> str | None:
        tr = (k.translations or {}).get(language) or {}
        if field == "caution":
            return tr.get("caution") or (k.conditions or {}).get("caution")
        return tr.get(field) or getattr(k, field)

    return SimilarOut(
        inspection_id=inspection_id,
        defect_codes=codes,
        defect_names=[similar_cases.defect_name(c) for c in codes],
        knowhow=[
            SimilarKnowhowOut(
                knowhow_id=h.knowhow.knowhow_id,
                title=localized(h.knowhow, "title"),
                content=localized(h.knowhow, "content"),
                caution=localized(h.knowhow, "caution"),
                defect_codes=h.knowhow.defect_codes or [],
                author_name=h.author_name,
                created_at=h.knowhow.created_at,
                similarity=h.similarity,
            )
            for h in knowhow
        ],
        actions=[
            SimilarActionOut(
                action_id=h.action.action_id,
                inspection_id=h.action.inspection_id,
                content=h.content,
                content_language=h.content_language,
                result_status=h.action.result_status,
                effective=h.effective,
                performed_by=h.action.performed_by,
                performed_at=h.action.performed_at,
                defect_codes=h.defect_codes,
            )
            for h in actions
        ],
        recommendation=similar_cases.recommendation_of(knowhow, actions, codes, language),
    )


@router.patch("/{inspection_id}/severity", response_model=InspectionOut)
def update_severity(
    inspection_id: int,
    payload: SeverityUpdate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> InspectionOut:
    inspection = db.get(Inspection, inspection_id)
    if inspection is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "판정을 찾을 수 없습니다")
    require_process(who.principal, inspection.process_id)

    inspection.severity_grade = payload.severity_grade
    inspection.severity_note = payload.severity_note
    inspection.severity_by = who.user.user_id
    inspection.severity_at = dt.datetime.now(dt.timezone.utc)
    db.commit()
    db.refresh(inspection)

    defects = list(
        db.scalars(select(InspectionDefect).where(InspectionDefect.inspection_id == inspection_id))
    )
    actions = list(
        db.scalars(
            select(ActionRecord)
            .where(ActionRecord.inspection_id == inspection_id)
            .order_by(ActionRecord.performed_at)
        )
    )
    return _to_out(
        inspection,
        defects,
        db.get(WeldSample, inspection.sample_id),
        part_side.process_codes(db),
        actions=_actions_out(db, actions, who.language),
        thresholds=defect_thresholds.thresholds_for(db, [inspection.process_id]),
    )


@router.post(
    "/{inspection_id}/actions", response_model=ActionOut, status_code=status.HTTP_201_CREATED
)
def create_action(
    inspection_id: int,
    payload: ActionCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> ActionOut:
    inspection = db.get(Inspection, inspection_id)
    if inspection is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "판정을 찾을 수 없습니다")
    require_process(who.principal, inspection.process_id)

    # 메모는 영어로 저장한다 (11-16 팀 회의). 번역이 안 되면 저장하지 않는다 — 화면에 쓴 글이 남아 있어 다시 누르면 된다
    language = who.language
    try:
        content = memo_translation.to_storage(payload.content, language)
    except translate.TranslateError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"메모를 영어로 바꾸지 못해 저장하지 않았습니다 — {exc}"
        ) from exc
    except memo_translation.TranslationUnavailable as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "번역이 설정되지 않아 저장하지 않았습니다(OPENAI_API_KEY 없음)",
        ) from exc

    action = ActionRecord(
        inspection_id=inspection_id,
        content=content,
        source_language=language,
        content_language=STORAGE_LANGUAGE,
        param_before=payload.param_before,
        param_after=payload.param_after,
        result_status=payload.result_status,
        performed_by=who.user.user_id,
    )
    db.add(action)

    # 조치기록 저장은 TASK 확인 경로 2가지 중 하나다(설계서 3.5) — 아직 확인 안 된
    # TASK만 여기서 자동으로 넘긴다.
    task = db.scalar(select(Task).where(Task.inspection_id == inspection_id))
    if task is not None and task.status == "NEW":
        task.status = "ACKNOWLEDGED"
        task.acknowledged_by = who.user.user_id
        task.acknowledged_at = dt.datetime.now(dt.timezone.utc)
        task.ack_source = "ACTION_SAVED"

    db.commit()
    db.refresh(action)
    return _actions_out(db, [action], language)[0]
