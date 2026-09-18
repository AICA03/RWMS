"""다중 라벨 손실함수 — BCE(pos_weight) vs Focal Loss 비교군.

code-review(2026-09-14) 지적: 클래스별 고정 pos_weight + 전역 스칼라 임계값 조합은
pos_weight가 큰 희귀 결함 클래스의 확률을 과하게 부풀려 임계값 근처 판정을 왜곡할 수 있다.
Focal Loss는 샘플별로 "이미 잘 맞히고 있는" 항의 기여를 동적으로 낮춰(gamma) 같은 문제를
클래스 단위 고정 가중치가 아닌 방식으로 완화한다 — 실측으로 어느 쪽이 나은지 비교한다.

둘 다 같은 시그니처: criterion(logits, targets) -> scalar loss.
"""
from __future__ import annotations

from typing import Callable

import torch
from torchvision.ops import sigmoid_focal_loss

Criterion = Callable[[torch.Tensor, torch.Tensor], torch.Tensor]

LOSS_NAMES = ("bce", "focal")


def make_criterion(name: str, pos_weight: torch.Tensor) -> Criterion:
    """이름으로 손실함수를 만든다. train.py --loss와 짝을 이룬다."""
    if name == "bce":
        base = torch.nn.BCEWithLogitsLoss(pos_weight=pos_weight)
        return lambda logits, targets: base(logits, targets)
    if name == "focal":
        # alpha는 양성 항의 가중치다 (torchvision: alpha_t = alpha*targets + (1-alpha)*(1-targets)).
        # 0.75는 같은 오차에서 양성 손실을 음성의 3배(0.75/0.25)로 만들어 희귀 결함 양성을
        # 우대한다 — bce(pos_weight 10~30)와 "양성 우대" 방향을 맞춘 비교군 설계.
        # 원 논문 기본값 0.25는 gamma와의 상호작용 속에 검출 태스크에서 최적이었던 값일 뿐이며
        # (RetinaNet도 양성 앵커는 희귀했다), 여기 그대로 쓰면 양성을 오히려 3배 누른다 —
        # 이 방향은 test_losses가 손실비 3.0으로 고정한다.
        # gamma=2.0은 쉬운 샘플의 손실 기여를 동적으로 낮춰 고정 pos_weight를 대신한다.
        return lambda logits, targets: sigmoid_focal_loss(
            logits, targets, alpha=0.75, gamma=2.0, reduction="mean"
        )
    raise ValueError(f"모르는 손실함수: {name!r} — 가능한 값: {LOSS_NAMES}")
