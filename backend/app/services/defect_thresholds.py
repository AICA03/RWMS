"""공정별 결함 임계값 — 조회 · 저장 · 과거 판정 재적용 (11-27, 프론트 요청 노션 11/26 → 11/27 B안).

- 값의 출처는 둘이다. 표 `process_defect_threshold` 에 (공정, 코드) 행이 있으면 그 값, 없으면 서버 설정
  (`ml_bridge.DISPLAY_THRESHOLDS` → `DISPLAY_THRESHOLD`). 11-27 팀장 결정값(용락 0.14 · 크랙 0.19 · 과볼록 0.3 ·
  기공 0.3)이 서버 설정에 있어 저장 전에도 화면·판정이 그 값으로 돈다.
- 새 판정은 `judge_sample` 이 `per_code_for` 로 그 공정의 값을 받아 가른다.
- 저장(`save`)하면 그 공정의 **과거 모델 판정**을 다시 가른다(`reapply`) — 모델은 다시 돌리지 않고 저장된 확률
  (`inspection_defect.probability` · `inspection.beads[].defects[].probability`)만 새 기준과 비교한다.
  작업자가 남긴 조치 기록과 확정 판정(final_status — 마지막 조치의 `[판정:…]`)은 건드리지 않고, 결함이 된 판정에
  TASK 가 없으면 만들고, 있던 TASK(완료 포함)는 그대로 둔다. 판정이 정상으로 바뀌어도 TASK 는 지우지 않는다 —
  이미 작업자가 보고 확인한 기록일 수 있다. 사진이 없어 보류(HOLD)인 판정은 기준과 무관하다.
- 보고서 `params.snapshot` 과 자동 호출 집계(`daily_bead_defect`)는 만든 순간의 값이라 다시 쓰지 않는다.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import Inspection, InspectionDefect, Process, ProcessDefectThreshold, Task
from app.services import ml_bridge
from app.services.inspections import set_status
from app.services.judgement import DEFECT_CODES, NOT_JUDGED

# 화면이 다루는 네 코드 (frontend/src/api/defectThresholdValues.ts 의 DEFECT_THRESHOLD_CODES 와 같다)
CODES: tuple[str, ...] = ("C08", "C09", "C05", "C01")
# 판정에서 빼는 코드 — 확률은 있어도 기준을 넘은 것으로 치지 않는다 (judgement.NOT_JUDGED)
_NOT_JUDGED_CODES = frozenset(DEFECT_CODES[n] for n in NOT_JUDGED)


def default_thresholds() -> dict[str, float]:
    """서버 설정의 코드별 값 — 표에 행이 없는 (공정, 코드)의 기준."""
    return {
        code: float(ml_bridge.DISPLAY_THRESHOLDS.get(code, ml_bridge.DISPLAY_THRESHOLD))
        for code in CODES
    }


def _common() -> float:
    return float(ml_bridge.DISPLAY_THRESHOLD)


def thresholds_for(db: Session, process_ids: Iterable[int]) -> dict[int, dict[str, float]]:
    """공정 → 코드별 기준(네 코드 전부). 표의 값이 서버 설정을 덮는다."""
    ids = list(dict.fromkeys(process_ids))
    out = {pid: default_thresholds() for pid in ids}
    if not ids:
        return out
    for row in db.scalars(
        select(ProcessDefectThreshold).where(ProcessDefectThreshold.process_id.in_(ids))
    ):
        if row.defect_code in out[row.process_id]:
            out[row.process_id][row.defect_code] = float(row.threshold)
    return out


def per_code_for(db: Session, process_id: int) -> dict[str, float]:
    """판정에 넘길 코드별 기준 — 네 코드는 공정 값, 그 밖의 코드는 서버 설정 그대로."""
    return {**dict(ml_bridge.DISPLAY_THRESHOLDS), **thresholds_for(db, [process_id])[process_id]}


def _cut(per_code: Mapping[str, float], code: str) -> float:
    return float(per_code.get(code, _common()))


def _over(per_code: Mapping[str, float], code: str, probability: float) -> bool:
    return code not in _NOT_JUDGED_CODES and float(probability) >= _cut(per_code, code)


@dataclass
class Reapplied:
    inspections: int = 0  # 다시 본 판정 수
    changed: int = 0  # 모델 판정(status)이 바뀐 수
    tasks_created: int = 0


def reapply(db: Session, process_ids: Iterable[int]) -> Reapplied:
    """그 공정들의 과거 모델 판정을 지금 기준으로 다시 가른다. 커밋은 부르는 쪽이 한다."""
    ids = list(dict.fromkeys(process_ids))
    out = Reapplied()
    if not ids:
        return out
    cuts = {pid: per_code_for(db, pid) for pid in ids}
    inspections = list(
        db.scalars(
            select(Inspection).where(
                Inspection.process_id.in_(ids),
                Inspection.status.in_(("NORMAL", "DEFECT")),
                Inspection.image_missing.is_(False),
            )
        )
    )
    if not inspections:
        return out
    by_id = {i.inspection_id: i for i in inspections}
    defects: dict[int, list[InspectionDefect]] = {iid: [] for iid in by_id}
    for d in db.scalars(
        select(InspectionDefect).where(InspectionDefect.inspection_id.in_(list(by_id)))
    ):
        defects[d.inspection_id].append(d)
    has_task = set(
        db.scalars(select(Task.inspection_id).where(Task.inspection_id.in_(list(by_id))))
    )

    for iid, insp in by_id.items():
        per_code = cuts[insp.process_id]
        out.inspections += 1
        for d in defects[iid]:
            over = _over(per_code, d.defect_code, d.probability)
            if d.is_over_threshold != over:
                d.is_over_threshold = over
        if insp.beads is not None:
            beads = []
            for b in insp.beads:
                if b.get("status") == "HOLD":  # 비드 사진이 없던 것 — 기준과 무관
                    beads.append(b)
                    continue
                ds = [
                    {**d, "is_over_threshold": _over(per_code, d["defect_code"], d["probability"])}
                    for d in b.get("defects", [])
                ]
                beads.append(
                    {
                        **b,
                        "defects": ds,
                        "status": "DEFECT" if any(x["is_over_threshold"] for x in ds) else "NORMAL",
                    }
                )
            insp.beads = beads  # JSONB 는 통째로 다시 넣어야 변경이 잡힌다
            status = set_status([b["status"] for b in beads])
        else:
            status = "DEFECT" if any(d.is_over_threshold for d in defects[iid]) else "NORMAL"
        if status != insp.status:
            insp.status = status
            out.changed += 1
        if status == "DEFECT" and iid not in has_task:
            db.add(Task(inspection_id=iid))
            has_task.add(iid)
            out.tasks_created += 1
    return out


def save(
    db: Session,
    process_ids: Iterable[int],
    patch: Mapping[str, float],
    user_id: int | None,
) -> tuple[dict[int, dict[str, float]], Reapplied]:
    """고친 코드만 공정별로 저장(없던 코드는 지금 기준을 그대로 둠)하고 과거 판정에 재적용한 뒤 커밋한다.
    `process_ids` 는 존재하는 공정이어야 한다 — 부르는 쪽이 검사한다."""
    ids = list(dict.fromkeys(process_ids))
    now = dt.datetime.now(dt.timezone.utc)
    rows = [
        {
            "process_id": pid,
            "defect_code": code,
            "threshold": round(float(value), 4),
            "updated_by": user_id,
            "updated_at": now,
        }
        for pid in ids
        for code, value in patch.items()
    ]
    if rows:
        stmt = insert(ProcessDefectThreshold).values(rows)
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=["process_id", "defect_code"],
                set_={
                    "threshold": stmt.excluded.threshold,
                    "updated_by": stmt.excluded.updated_by,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
        )
    result = reapply(db, ids)
    db.commit()
    return thresholds_for(db, ids), result


def process_ids_of(db: Session) -> list[int]:
    return list(db.scalars(select(Process.process_id).order_by(Process.process_id)))
