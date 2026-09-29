"""판정 생성 — 샘플 하나를 이미지 채널로 판정해 `inspection` 계열 행을 만든다.

화면의 `POST /api/inspections` 와 스트림 시뮬레이션(`stream.py`)이 같은 함수를
쓴다. 판정 규칙은 `judgement.py`, 모델 호출은 `ml_bridge.py` 에 있고 여기는 그
결과를 DB 행으로 옮기는 일만 한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import WELD_DATA_ROOT
from app.db.models import Inspection, InspectionDefect, Task, WeldSample
from app.services.ml_bridge import classify_image


@dataclass
class Judged:
    inspection: Inspection
    defects: list[InspectionDefect]
    note: str | None  # 더미 모델이면 그 이유


def judge_sample(db: Session, sample: WeldSample, process_id: int) -> Judged:
    """샘플을 판정하고 커밋한다. 결함·판단 보류면 TASK 도 만든다 (설계서 3.5, FR-24)."""
    # weld_sample.image_paths 는 WELD_DATA_ROOT 기준 상대경로다 (scripts/load_intel.py)
    root = Path(WELD_DATA_ROOT) if WELD_DATA_ROOT else Path(".")
    image_paths = [root / p for p in (sample.image_paths or [])]
    result = classify_image(image_paths, category_hint=sample.category)

    inspection = Inspection(
        sample_id=sample.sample_id,
        process_id=process_id,
        status=result.status,
        threshold=result.threshold if result.threshold is not None else 0.800,
        is_conflict=False,  # 채널 불일치는 2차(오디오·센서)에서
        image_score=result.image_score,
        image_missing=not image_paths,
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
            defect_code=d.defect_code,
            probability=d.probability,
            is_over_threshold=d.is_over_threshold,
        )
        for d in result.defects
    ]
    db.add_all(defects)
    db.commit()
    db.refresh(inspection)
    return Judged(inspection=inspection, defects=defects, note=result.note)
