"""판정 규칙 — 모델 확률을 판정으로 바꾼다. 모델도 DB도 HTTP도 모른다.

1차 MVP는 이미지 채널 단독이다. 규칙은 셋뿐이다.

1. 소프트맥스 11클래스(Good + 결함 9 + 복합) → 결함 라벨 9개 점수.
   복합 폴더(기공+과용입)의 확률은 두 라벨에 **더한다** (ml/src/evaluate_cls.py 와 같다).
2. 이미지 5장이면 라벨별 점수를 **산술평균**한다 (설계서 3.2).
3. 라벨 점수가 하나라도 임계값 이상이면 DEFECT, 전부 미만이면 NORMAL.
   이미지가 없으면 HOLD. 채널 불일치는 2차(오디오·센서)에서 붙는다.

이상 점수(`inspection.image_score`)는 1 − P(Good) 의 평균이다 (28차 보고서의
이상탐지 AUC 정의). Good 헤드가 없는 모델이면 라벨 점수의 최댓값을 쓴다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Sequence

# 코드 정의서(설계서 4장). 표기명 → 코드. 순서가 곧 C01~C09 다.
DEFECT_CODES: dict[str, str] = {
    "Porosity": "C01",
    "Spatter": "C02",
    "Undercut": "C03",
    "Overlap": "C04",
    "Excessive_Convexity": "C05",
    "Excessive_Penetration": "C06",
    "Lack_of_Fusion": "C07",
    "Burnthrough": "C08",
    "Crater_Cracks": "C09",
}
DEFECT_NAMES: dict[str, str] = {code: name for name, code in DEFECT_CODES.items()}

GOOD = "Good"
# 원본 CATEGORY 의 복합 클래스. 학습 폴더에 그대로 있고 두 라벨로 펼친다 (A-1-1).
COMPOSITE: dict[str, tuple[str, ...]] = {
    "Porosity_w_Excessive_Penetration": ("Porosity", "Excessive_Penetration"),
}


@dataclass(frozen=True)
class ImageScores:
    """이미지 1장의 결함 라벨 점수와 이상 점수."""

    labels: dict[str, float]  # 표기명 → 점수 (0~1)
    anomaly: float  # 1 − P(Good). Good 헤드가 없으면 라벨 최댓값


@dataclass(frozen=True)
class DefectProbability:
    """`inspection_defect` 한 행. 임계값 미만도 담는다 (설계서 3.3)."""

    defect_code: str
    name: str
    probability: float
    is_over_threshold: bool


@dataclass(frozen=True)
class Judgement:
    """`inspection` 의 status · image_score · threshold 와 결함 행들."""

    status: str  # NORMAL | DEFECT | HOLD
    image_score: float | None
    threshold: float
    defects: list[DefectProbability] = field(default_factory=list)


def scores_from_softmax(names: Mapping[int, str], probs: Sequence[float]) -> ImageScores:
    """소프트맥스 출력 한 줄을 결함 라벨 9개 점수로 바꾼다.

    `names` 는 모델이 들고 있는 {인덱스: 폴더명}. 학습 폴더 이름은 원본 CATEGORY
    와 같다. 모델에 없는 라벨은 0 이다 (Warping 을 뺀 모델이면 그 자리는 애초에 없다).
    """
    col = {name: i for i, name in names.items()}
    labels = {name: 0.0 for name in DEFECT_CODES}
    for name in DEFECT_CODES:
        if name in col:
            labels[name] += float(probs[col[name]])
    for comp, parts in COMPOSITE.items():
        if comp in col:
            for name in parts:
                labels[name] += float(probs[col[comp]])
    if GOOD in col:
        anomaly = 1.0 - float(probs[col[GOOD]])
    else:
        anomaly = max(labels.values()) if labels else 0.0
    return ImageScores(labels=labels, anomaly=anomaly)


def average_scores(per_image: Sequence[ImageScores]) -> ImageScores:
    """이미지 여러 장의 점수를 산술평균한다 (설계서 3.2). 빈 목록은 넣지 않는다."""
    if not per_image:
        raise ValueError("평균할 이미지 점수가 없다")
    n = len(per_image)
    labels = {name: sum(s.labels.get(name, 0.0) for s in per_image) / n for name in DEFECT_CODES}
    anomaly = sum(s.anomaly for s in per_image) / n
    return ImageScores(labels=labels, anomaly=anomaly)


def decide(scores: ImageScores | None, threshold: float) -> Judgement:
    """샘플 점수 하나를 판정으로. `scores` 가 None 이면 이미지가 없는 것 → HOLD."""
    if scores is None:
        return Judgement(status="HOLD", image_score=None, threshold=threshold)
    defects = [
        DefectProbability(
            defect_code=DEFECT_CODES[name],
            name=name,
            probability=round(scores.labels[name], 4),
            is_over_threshold=scores.labels[name] >= threshold,
        )
        for name in DEFECT_CODES
    ]
    status = "DEFECT" if any(d.is_over_threshold for d in defects) else "NORMAL"
    return Judgement(
        status=status,
        image_score=round(scores.anomaly, 4),
        threshold=threshold,
        defects=defects,
    )
