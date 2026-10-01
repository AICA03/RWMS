"""이미지 채널 연결점 — 가중치 없이 배선을 확인한다.

실제 모델 대신 softmax 행을 돌려주는 가짜를 끼운다. 가중치 경로가 없으면 더미(HOLD)다.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services import ml_bridge
from app.services.judgement import GOOD

NAMES = {0: GOOD, 1: "Spatter", 2: "Porosity_w_Excessive_Penetration"}


class FakeModel:
    """`ml_bridge.Classifier` 와 같은 모양. 장마다 정해진 softmax 를 준다."""

    names = NAMES

    def __init__(self, rows):
        self.rows = rows
        self.seen: list[Path] = []

    def predict(self, paths):
        self.seen.extend(paths)
        return self.rows[: len(paths)]


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    monkeypatch.setattr(ml_bridge, "_classifier", None)
    monkeypatch.setattr(ml_bridge, "MODEL_WEIGHTS", None)
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.80)


def test_without_weights_returns_stub_hold():
    r = ml_bridge.classify_image([Path("a.jpg")])
    assert r.status == "HOLD" and r.is_stub and r.defects == []
    assert "모델" in (r.note or "")


def test_no_images_is_hold_even_with_model(monkeypatch):
    monkeypatch.setattr(ml_bridge, "_classifier", FakeModel([]))
    r = ml_bridge.classify_image([])
    assert r.status == "HOLD" and not r.is_stub
    assert "이미지 없음" in (r.note or "")


def test_five_images_are_averaged_then_thresholded(monkeypatch):
    fake = FakeModel(
        [
            [0.1, 0.9, 0.0],
            [0.1, 0.9, 0.0],
            [0.3, 0.7, 0.0],
            [0.3, 0.7, 0.0],
            [0.2, 0.8, 0.0],
        ]
    )
    monkeypatch.setattr(ml_bridge, "_classifier", fake)
    paths = [Path(f"{i}.jpg") for i in range(5)]
    r = ml_bridge.classify_image(paths)
    assert fake.seen == paths
    assert r.status == "DEFECT" and not r.is_stub
    assert r.threshold == 0.80
    spatter = next(d for d in r.defects if d.defect_code == "C02")
    assert spatter.probability == pytest.approx(0.8)
    assert spatter.is_over_threshold
    assert r.image_score == pytest.approx(0.8)  # 1 − mean P(Good)
    assert len(r.defects) == 9


def test_threshold_setting_changes_verdict(monkeypatch):
    monkeypatch.setattr(ml_bridge, "_classifier", FakeModel([[0.5, 0.5, 0.0]]))
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.60)
    assert ml_bridge.classify_image([Path("a.jpg")]).status == "NORMAL"
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.50)
    assert ml_bridge.classify_image([Path("a.jpg")]).status == "DEFECT"


def test_composite_flags_two_codes(monkeypatch):
    monkeypatch.setattr(ml_bridge, "_classifier", FakeModel([[0.05, 0.0, 0.95]]))
    r = ml_bridge.classify_image([Path("a.jpg")])
    assert sorted(d.defect_code for d in r.defects if d.is_over_threshold) == ["C01", "C06"]
