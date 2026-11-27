"""판정 규칙 — 모델 확률을 판정으로 바꾼다. 모델도 DB도 HTTP도 모른다.

1차 MVP는 이미지 채널 단독이다. 규칙은 셋뿐이다.

1. 소프트맥스 한 줄 → 결함 라벨 11개 점수 (C01~C11).
   Intel 모델은 11클래스(Good + 결함 9 + 복합)이고 복합 폴더(기공+과용입)의 확률은 두 라벨에
   **더한다** (ml/src/evaluate_cls.py 와 같다). 현장 모델(10-30 시연 모델)은 8클래스 소문자
   이름(`good`·`crack`·`missing`…)이라 `CLASS_ALIASES` 로 표기명에 맞춘다. 모델에 없는 라벨은 0.
2. **판정 단위는 사진 1장**이다 (2026-09-29 결정 — 현장은 샘플당 카메라 1대라 Intel 의
   5장은 각각 별개의 판정으로 흘린다. 설계서 v1.6 3.2). 평균하지 않는다.
3. 라벨 점수가 하나라도 임계값 이상이면 DEFECT, 전부 미만이면 NORMAL.
   이미지가 없으면 HOLD. 채널 불일치는 2차(오디오·센서)에서 붙는다.
   단 `NOT_JUDGED`(오버랩 C04)는 판정에서 뺀다 — 라벨이 오버랩이어도 정상(10-30 팀 결정).
   확률은 그대로 돌려주되 `is_over_threshold` 는 항상 False 다.

이상 점수(`inspection.image_score`)는 1 − P(Good) 이다 (28차 보고서의
이상탐지 AUC 정의). Good 헤드가 없는 모델이면 라벨 점수의 최댓값을 쓴다.
트랙 B 멀티라벨 모델(`multilabel=True`, 11-27 — 클래스마다 시그모이드라 점수 합이 1 이 아니다)도
라벨 점수의 최댓값이다 = 결함 4종 점수의 최댓값 (ml/field_cls/release/v11_811_Boc6_1113/README).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Sequence

# 코드 정의서(설계서 4장). 표기명 → 코드. 순서가 곧 C01~C11 다.
# C10·C11 은 현장 모델의 작업 누락·편용접 — 10-30 팀 결정으로 추가. 옛 코드표(09-28 이전)의
# C10=Crater_Cracks 와는 다른 코드다.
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
    "Missing_Weld": "C10",
    "Off_Weld": "C11",
}
DEFECT_NAMES: dict[str, str] = {code: name for name, code in DEFECT_CODES.items()}

GOOD = "Good"
# 판정에서 빼는 라벨 (10-30 팀 결정: 오버랩은 라벨이 그렇더라도 정상). 확률은 응답·DB 에 남긴다.
NOT_JUDGED: frozenset[str] = frozenset({"Overlap"})
# 원본 CATEGORY 의 복합 클래스. 학습 폴더에 그대로 있고 두 라벨로 펼친다 (A-1-1).
COMPOSITE: dict[str, tuple[str, ...]] = {
    "Porosity_w_Excessive_Penetration": ("Porosity", "Excessive_Penetration"),
}
# 현장 분류 모델(ml/field_cls/release/demo_1030)의 클래스 이름 → 표기명. 모델 내장 순서는
# burnthrough · crack · good · missing · offweld · overconvex · overlap · porosity 다.
CLASS_ALIASES: dict[str, str] = {
    "good": GOOD,
    "porosity": "Porosity",
    "crack": "Crater_Cracks",
    "burnthrough": "Burnthrough",
    "overconvex": "Excessive_Convexity",
    "overlap": "Overlap",
    "missing": "Missing_Weld",
    "offweld": "Off_Weld",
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


def scores_from_softmax(
    names: Mapping[int, str], probs: Sequence[float], multilabel: bool = False
) -> ImageScores:
    """모델 출력 한 줄(softmax, 또는 `multilabel` 이면 클래스별 시그모이드)을 결함 라벨 11개 점수로 바꾼다.

    `names` 는 모델이 들고 있는 {인덱스: 폴더명}. Intel 모델의 폴더 이름은 원본 CATEGORY
    와 같고, 현장 모델의 소문자 이름은 `CLASS_ALIASES` 로 맞춘다. 모델에 없는 라벨은 0 이다
    (Warping 을 뺀 모델이면 그 자리는 애초에 없다). `multilabel` 이면 이상 점수는 1 − P(Good) 이 아니라
    라벨 점수의 최댓값이다(점수가 서로 독립이라 P(Good) 과 결함 점수가 합 1 로 묶이지 않는다).
    """
    col = {CLASS_ALIASES.get(name, name): i for i, name in names.items()}
    labels = {name: 0.0 for name in DEFECT_CODES}
    for name in DEFECT_CODES:
        if name in col:
            labels[name] += float(probs[col[name]])
    for comp, parts in COMPOSITE.items():
        if comp in col:
            for name in parts:
                labels[name] += float(probs[col[comp]])
    if GOOD in col and not multilabel:
        anomaly = 1.0 - float(probs[col[GOOD]])
    else:
        anomaly = max(labels.values()) if labels else 0.0
    return ImageScores(labels=labels, anomaly=anomaly)


def decide(
    scores: ImageScores | None,
    threshold: float,
    per_code: Mapping[str, float] | None = None,
) -> Judgement:
    """사진 1장의 점수를 판정으로. `scores` 가 None 이면 이미지가 없는 것 → HOLD.

    `per_code`(결함 코드 → 임계값, 11-27 팀장 결정 — 용락 0.14 · 크랙 0.19 · 과볼록 0.3 · 기공 0.3)가 있으면 그 코드는
    그 값으로, 없는 코드는 `threshold` 로 가른다. `Judgement.threshold`(= inspection.threshold 열, 값 하나)에는 공통값이 남는다.
    """
    if scores is None:
        return Judgement(status="HOLD", image_score=None, threshold=threshold)
    cuts = per_code or {}
    defects = [
        DefectProbability(
            defect_code=DEFECT_CODES[name],
            name=name,
            probability=round(scores.labels[name], 4),
            is_over_threshold=name not in NOT_JUDGED
            and scores.labels[name] >= cuts.get(DEFECT_CODES[name], threshold),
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
