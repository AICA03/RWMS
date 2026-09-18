"""클래스 정의, manifest CATEGORY → multi-hot 변환, 판정 우선순위 디코딩.

10클래스 = 결함 10종. 근거: ADR-003(2026-09-16 개정), FR-03.
정상(Good)은 별도 헤드가 아니라 "결함이 전부 임계값 미만"으로 판정한다.
복합 카테고리(Porosity_w_Excessive_Penetration)는 별도 클래스가 아니라
Porosity·Excessive_Penetration 두 자리에 1을 놓는 multi-hot으로 처리한다.
"""
from __future__ import annotations

import torch

# 결함 10종(알파벳순). 이 순서가 모델 출력 벡터의 인덱스다.
CLASSES = [
    "Burnthrough",
    "Crater_Cracks",
    "Excessive_Convexity",
    "Excessive_Penetration",
    "Lack_of_Fusion",
    "Overlap",
    "Porosity",
    "Spatter",
    "Undercut",
    "Warping",
]
NUM_CLASSES = len(CLASSES)  # 10

# manifest CATEGORY 값 → 라벨 목록. Good은 빈 목록(전부 0), 복합 카테고리만 두 개로 풀린다.
_CATEGORY_TO_LABELS = {name: [name] for name in CLASSES}
_CATEGORY_TO_LABELS["Good"] = []
_CATEGORY_TO_LABELS["Porosity_w_Excessive_Penetration"] = [
    "Porosity",
    "Excessive_Penetration",
]

# 판정 상태 (FR-03·AIR-03)
NORMAL = "정상"

# 표시 임계값 기본값 (FR-03 "기본 80%"). 학습·평가·추론이 전부 이 상수를 공유한다.
# 실제 운용 임계값은 검증셋에서 F1 최대 기준으로 선정해 체크포인트에 기록된다 (B-6).
DEFAULT_THRESHOLD = 0.8


def category_to_multihot(category: str) -> torch.Tensor:
    """manifest의 CATEGORY 문자열을 10칸 multi-hot 벡터로 바꾼다."""
    try:
        labels = _CATEGORY_TO_LABELS[category]
    except KeyError:
        raise ValueError(f"모르는 CATEGORY: {category!r}") from None
    vec = torch.zeros(NUM_CLASSES)
    for name in labels:
        vec[CLASSES.index(name)] = 1.0
    return vec


def decode_prediction(probs: torch.Tensor, threshold: float = DEFAULT_THRESHOLD) -> list[str]:
    """sigmoid 확률 10칸을 판정 결과로 디코딩한다 (ADR-003 2026-09-16 개정).

    1) 결함이 하나라도 임계값 이상 → 그 결함들만 반환
    2) 결함 전부 미만 → ["정상"]
    """
    if probs.shape != (NUM_CLASSES,):
        raise ValueError(f"확률 벡터 shape이 ({NUM_CLASSES},)가 아님: {tuple(probs.shape)}")
    defects = [CLASSES[i] for i in range(NUM_CLASSES) if probs[i].item() >= threshold]
    if defects:
        return defects
    return [NORMAL]
