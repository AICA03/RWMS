"""이미지 채널 판정 연결점.

지금은 실제 모델이 없다 — 이 backend는 아직 ML 의존성(torch·ultralytics
등)을 쓰지 않는다(`requirements.txt` 참고). 그래서 `classify_image()`는
항상 판단보류(HOLD)로 응답하는 더미다. 실제 추론을 붙이기로 결정되면 이
파일 안만 바꾸면 된다 — `app/api/inspections.py`는 이 함수의 반환 모양만
보고 짜여 있어서 안 건드려도 된다.

결함 코드는 `데이터베이스_설계서.md` 4장(v1.4, 2026-09-28 확정) 표 그대로.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

DEFECT_NAMES: dict[str, str] = {
    "C01": "Porosity",
    "C02": "Spatter",
    "C03": "Undercut",
    "C04": "Overlap",
    "C05": "Excessive_Convexity",
    "C06": "Excessive_Penetration",
    "C07": "Lack_of_Fusion",
    "C08": "Burnthrough",
    "C09": "Crater_Cracks",
}


@dataclass
class DefectProbability:
    """`inspection_defect` 한 행에 대응 — 임계값 미만도 포함해서 전부 담는다."""

    defect_code: str
    name: str
    probability: float
    is_over_threshold: bool


@dataclass
class ChannelResult:
    """이미지 채널 판정 1건 — `inspection` 테이블의 image_* 컬럼에 대응."""

    status: str  # "NORMAL" | "DEFECT" | "HOLD"(더미·판단 보류)
    image_score: float | None
    threshold: float | None
    is_stub: bool
    defects: list[DefectProbability] = field(default_factory=list)
    note: str | None = None


def classify_image(image_paths: list[Path]) -> ChannelResult:
    """샘플의 이미지로 결함 여부를 판정한다. 지금은 항상 더미 응답."""
    if not image_paths:
        return ChannelResult(
            status="HOLD",
            image_score=None,
            threshold=None,
            is_stub=True,
            note="이미지 없음 — image_missing 처리 대상",
        )
    return ChannelResult(
        status="HOLD",
        image_score=None,
        threshold=None,
        is_stub=True,
        note="ML 모델 미연결 — backend가 아직 ML 의존성을 안 씀. 연결 방식은 팀 결정 필요.",
    )
