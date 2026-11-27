import pytest
import torch

from labels import (
    CLASSES,
    NORMAL,
    NUM_CLASSES,
    category_to_multihot,
    decode_prediction,
)


def test_클래스는_10개_결함뿐이고_Good이_없다():
    assert NUM_CLASSES == 10
    assert "Good" not in CLASSES


def test_단일_결함_카테고리는_한_자리만_1():
    vec = category_to_multihot("Porosity")
    assert vec.sum().item() == 1.0
    assert vec[CLASSES.index("Porosity")].item() == 1.0


def test_Good은_전부_0():
    vec = category_to_multihot("Good")
    assert vec.sum().item() == 0.0


def test_복합_카테고리는_두_자리가_1():
    vec = category_to_multihot("Porosity_w_Excessive_Penetration")
    assert vec.sum().item() == 2.0
    assert vec[CLASSES.index("Porosity")].item() == 1.0
    assert vec[CLASSES.index("Excessive_Penetration")].item() == 1.0


def test_모르는_카테고리는_에러():
    with pytest.raises(ValueError):
        category_to_multihot("Unknown_Defect")


def _probs(**overrides: float) -> torch.Tensor:
    vec = torch.full((NUM_CLASSES,), 0.1)
    for name, p in overrides.items():
        vec[CLASSES.index(name)] = p
    return vec


def test_결함_임계값_이상이면_그_결함만_반환():
    assert decode_prediction(_probs(Spatter=0.9)) == ["Spatter"]


def test_복수_결함_동시_반환():
    result = decode_prediction(_probs(Porosity=0.95, Excessive_Penetration=0.85))
    assert sorted(result) == ["Excessive_Penetration", "Porosity"]


def test_결함_전부_미만이면_정상():
    assert decode_prediction(_probs()) == [NORMAL]


def test_임계값은_이상이_기준_경계값_포함():
    assert decode_prediction(_probs(Warping=0.8)) == ["Warping"]
