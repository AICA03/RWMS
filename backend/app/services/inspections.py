"""판정 생성 — 샘플 하나를 이미지 채널로 판정해 `inspection` 계열 행을 만든다.

화면의 `POST /api/inspections` 와 스트림 시뮬레이션(`stream.py`)이 같은 함수를
쓴다. 판정 규칙은 `judgement.py`, 모델 호출은 `ml_bridge.py` 에 있고 여기는 그
결과를 DB 행으로 옮기는 일만 한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import media_file
from app.db.models import Inspection, InspectionDefect, Task, WeldSample
from app.services.ml_bridge import classify_image


@dataclass
class Judged:
    inspection: Inspection
    defects: list[InspectionDefect]
    note: str | None  # 더미 모델이면 그 이유


def judge_sample(
    db: Session, sample: WeldSample, process_id: int, image_no: int | None = None
) -> Judged:
    """샘플의 사진 1장(`image_no`, 0~4)을 판정하고 커밋한다. 결함·판단 보류면 TASK 도 만든다
    (설계서 3.5, FR-24). `image_no` 를 안 주면 첫 장. 사진이 없는 샘플은 HOLD."""
    paths = sample.image_paths or []
    if image_no is None:
        image_no = 0 if paths else None
    elif not 0 <= image_no < len(paths):
        raise ValueError(f"사진 순번 {image_no} 은 범위 밖입니다 (0~{len(paths) - 1})")
    # weld_sample.image_paths 는 WELD_DATA_ROOT(Intel) 또는 FIELD_DATA_ROOT(`field/…`) 기준 상대경로다
    image_path: Path | None = None
    if image_no is not None:
        found = media_file(paths[image_no])
        image_path = found[1] if found else Path(paths[image_no])
    result = classify_image(image_path, category_hint=sample.category)

    inspection = Inspection(
        sample_id=sample.sample_id,
        process_id=process_id,
        status=result.status,
        threshold=result.threshold if result.threshold is not None else 0.800,
        is_conflict=False,  # 채널 불일치는 2차(오디오·센서)에서
        image_no=image_no,
        image_score=result.image_score,
        image_missing=image_path is None,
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
