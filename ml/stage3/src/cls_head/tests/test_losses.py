import pytest
import torch

from labels import NUM_CLASSES
from losses import make_criterion


@pytest.mark.parametrize("name", ["bce", "focal"])
def test_손실_계산과_backward(name):
    criterion = make_criterion(name, pos_weight=torch.ones(NUM_CLASSES))
    logits = torch.randn(4, NUM_CLASSES, requires_grad=True)
    targets = torch.zeros(4, NUM_CLASSES)
    targets[0, 1] = 1
    targets[1, 3] = 1
    loss = criterion(logits, targets)
    assert loss.ndim == 0 and loss.item() > 0
    loss.backward()
    assert logits.grad is not None


def test_모르는_이름은_에러():
    with pytest.raises(ValueError):
        make_criterion("cross_entropy", pos_weight=torch.ones(NUM_CLASSES))


def test_focal_alpha는_양성을_3배_우대():
    # alpha=0.75 → 같은 오차(p=0.5 대칭점)에서 양성 항 손실이 음성 항의 3배(0.75/0.25).
    # 희귀 결함 양성을 우대하는 설계 방향 고정 — "논문 기본값 0.25"로 뒤집으면 여기서 잡힌다.
    criterion = make_criterion("focal", pos_weight=torch.ones(NUM_CLASSES))
    logits = torch.zeros(1, NUM_CLASSES)  # sigmoid(0)=0.5 — 양/음 대칭 지점
    pos_loss = criterion(logits, torch.ones(1, NUM_CLASSES)).item()
    neg_loss = criterion(logits, torch.zeros(1, NUM_CLASSES)).item()
    assert pos_loss / neg_loss == pytest.approx(3.0)


def test_정답에_가까울수록_손실_감소():
    targets = torch.zeros(2, NUM_CLASSES)
    targets[0, 0] = 1
    good_logits = (targets * 8) - 4  # 정답 자리 +4, 나머지 -4
    bad_logits = -good_logits
    for name in ["bce", "focal"]:
        criterion = make_criterion(name, pos_weight=torch.ones(NUM_CLASSES))
        assert criterion(good_logits, targets) < criterion(bad_logits, targets)
