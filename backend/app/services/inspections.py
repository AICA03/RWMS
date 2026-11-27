"""판정 생성 — 샘플 하나를 이미지 채널로 판정해 `inspection` 계열 행을 만든다.

화면의 `POST /api/inspections` 와 스트림 시뮬레이션(`stream.py`)이 같은 함수를
쓴다. 판정 규칙은 `judgement.py`, 모델 호출은 `ml_bridge.py` 에 있고 여기는 그
결과를 DB 행으로 옮기는 일만 한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import media_file
from app.db.models import Inspection, InspectionDefect, Process, Task, WeldSample
from app.services.ml_bridge import classify_image
from app.services.repeat_calls import record_repeat_calls


@dataclass
class Judged:
    inspection: Inspection
    defects: list[InspectionDefect]
    note: str | None  # 더미 모델이면 그 이유


def _photo_path(rel: str) -> Path:
    # weld_sample.image_paths 는 WELD_DATA_ROOT(Intel) 또는 FIELD_DATA_ROOT(`field/…`) 기준 상대경로다
    found = media_file(rel)
    return found[1] if found else Path(rel)


def set_status(bead_statuses: list[str]) -> str:
    """세트 판정 규칙 (10-28, API_REQUESTS.md 11절): 하나라도 DEFECT 면 DEFECT, 아니면 하나라도 HOLD 면 HOLD."""
    if "DEFECT" in bead_statuses:
        return "DEFECT"
    if "HOLD" in bead_statuses or not bead_statuses:
        return "HOLD"
    return "NORMAL"


def judge_sample(
    db: Session,
    sample: WeldSample,
    process_id: int,
    image_no: int | None = None,
    *,
    historical: bool = False,
) -> Judged:
    """샘플을 판정하고 커밋한다. 결함·판단 보류면 TASK 도 만든다 (설계서 3.5, FR-24).

    `image_no` 를 안 주면 **세트 판정**(10-28 결정: 제품 1개 = 비드 사진 5장) — 사진을 전부 모델에
    돌려 비드별 결과를 `inspection.beads` 에 두고, 세트 status 는 `set_status`, image_score 는 비드 최대,
    `inspection_defect` 는 코드별 비드 최대 확률이다. `image_no` 를 주면 그 1장만 판정한다(스트림 Intel 경로).
    사진이 없는 샘플은 HOLD."""
    # 순환 import (defect_thresholds 가 set_status 를 쓴다) 때문에 여기서 가져온다
    from app.services.defect_thresholds import per_code_for

    paths = sample.image_paths or []
    if image_no is not None and not 0 <= image_no < len(paths):
        raise ValueError(f"사진 순번 {image_no} 은 범위 밖입니다 (0~{len(paths) - 1})")
    per_code = per_code_for(db, process_id)  # 공정별 결함 임계값 (11-27)

    if image_no is not None or not paths:
        image_path = _photo_path(paths[image_no]) if image_no is not None else None
        result = classify_image(image_path, category_hint=sample.category, per_code=per_code)
        status, image_score, threshold, note = (
            result.status,
            result.image_score,
            result.threshold,
            result.note,
        )
        code_rows = [(d.defect_code, d.probability, d.is_over_threshold) for d in result.defects]
        beads = None
        image_missing = image_path is None
    else:
        results = [
            classify_image(_photo_path(p), category_hint=sample.category, per_code=per_code)
            for p in paths
        ]
        status = set_status([r.status for r in results])
        scores = [r.image_score for r in results if r.image_score is not None]
        image_score = max(scores) if scores else None
        threshold = next((r.threshold for r in results if r.threshold is not None), None)
        note = next((r.note for r in results if r.note), None)
        by_code: dict[str, tuple[float, bool]] = {}
        for r in results:
            for d in r.defects:
                prob, over = by_code.get(d.defect_code, (0.0, False))
                by_code[d.defect_code] = (max(prob, d.probability), over or d.is_over_threshold)
        code_rows = [(c, p, o) for c, (p, o) in by_code.items()]
        beads = [
            {
                "bead_no": n + 1,
                "image_no": n,
                "status": r.status,
                "image_score": r.image_score,
                "defects": [
                    {
                        "defect_code": d.defect_code,
                        "probability": d.probability,
                        "is_over_threshold": d.is_over_threshold,
                    }
                    for d in r.defects
                ],
            }
            for n, r in enumerate(results)
        ]
        image_missing = False

    if not historical:
        # 판정 번호를 발급하기 전에 같은 공정의 저장 순서를 정한다. 추론은 잠금 밖에서 끝낸다.
        db.execute(
            select(Process.process_id)
            .where(Process.process_id == process_id)
            .with_for_update(key_share=True)
        )
    inspection = Inspection(
        sample_id=sample.sample_id,
        process_id=process_id,
        status=status,
        threshold=threshold if threshold is not None else 0.800,
        is_conflict=False,  # 채널 불일치는 2차(오디오·센서)에서
        image_no=image_no,
        image_score=image_score,
        image_missing=image_missing,
        beads=beads,
        audio_missing=True,
        sensor_missing=True,
    )
    db.add(inspection)
    db.flush()  # inspection_id 확보 (아직 커밋 전)

    if inspection.status in ("DEFECT", "HOLD"):
        db.add(Task(inspection_id=inspection.inspection_id))

    defects = [
        InspectionDefect(
            inspection_id=inspection.inspection_id,
            defect_code=code,
            probability=prob,
            is_over_threshold=over,
        )
        for code, prob, over in code_rows
    ]
    db.add_all(defects)
    if not historical:
        record_repeat_calls(db, inspection, defects)
    db.commit()
    db.refresh(inspection)
    return Judged(inspection=inspection, defects=defects, note=note)
