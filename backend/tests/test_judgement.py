"""판정 규칙 — 모델·DB 없이 숫자만으로 확인한다.

softmax 11클래스 → 라벨 9개 · 복합 펼치기 · 5장 평균 · 임계값 · 결측 HOLD.
"""

from __future__ import annotations

import pytest

from app.services.judgement import (
    DEFECT_CODES,
    ImageScores,
    average_scores,
    decide,
    scores_from_softmax,
)

# 김대호 28차 모델의 학습 폴더 11개 (원본 CATEGORY 이름, Warping 제외)
NAMES = {
    0: "Burnthrough",
    1: "Crater_Cracks",
    2: "Excessive_Convexity",
    3: "Excessive_Penetration",
    4: "Good",
    5: "Lack_of_Fusion",
    6: "Overlap",
    7: "Porosity",
    8: "Porosity_w_Excessive_Penetration",
    9: "Spatter",
    10: "Undercut",
}


def _probs(**by_name: float) -> list[float]:
    """이름으로 확률을 주고 나머지는 0. 합이 1이 되게 Good 에 남는 값을 준다."""
    row = [0.0] * len(NAMES)
    idx = {n: i for i, n in NAMES.items()}
    for name, p in by_name.items():
        row[idx[name]] = p
    if "Good" not in by_name:
        row[idx["Good"]] = max(0.0, 1.0 - sum(by_name.values()))
    return row


def test_labels_cover_all_nine_codes_in_order():
    s = scores_from_softmax(NAMES, _probs(Good=1.0))
    assert list(s.labels) == list(DEFECT_CODES)
    assert list(DEFECT_CODES.values()) == [f"C{i:02d}" for i in range(1, 10)]


def test_composite_probability_is_added_to_both_labels():
    s = scores_from_softmax(NAMES, _probs(Porosity=0.5, Porosity_w_Excessive_Penetration=0.3))
    assert s.labels["Porosity"] == pytest.approx(0.8)
    assert s.labels["Excessive_Penetration"] == pytest.approx(0.3)


def test_anomaly_is_one_minus_good():
    s = scores_from_softmax(NAMES, _probs(Good=0.9, Spatter=0.1))
    assert s.anomaly == pytest.approx(0.1)


def test_anomaly_falls_back_to_max_label_without_good_head():
    names = dict(enumerate(n for n in NAMES.values() if n != "Good"))  # 인덱스를 다시 매긴다
    probs = [0.0] * len(names)
    probs[list(names.values()).index("Spatter")] = 0.7
    assert scores_from_softmax(names, probs).anomaly == pytest.approx(0.7)


def test_average_is_arithmetic_mean_per_label():
    a = scores_from_softmax(NAMES, _probs(Spatter=0.9))
    b = scores_from_softmax(NAMES, _probs(Spatter=0.5))
    avg = average_scores([a, b])
    assert avg.labels["Spatter"] == pytest.approx(0.7)
    assert avg.anomaly == pytest.approx(0.7)


def test_average_of_nothing_is_an_error():
    with pytest.raises(ValueError):
        average_scores([])


def test_defect_when_any_label_reaches_threshold():
    j = decide(scores_from_softmax(NAMES, _probs(Undercut=0.85)), threshold=0.80)
    assert j.status == "DEFECT"
    over = [d for d in j.defects if d.is_over_threshold]
    assert [d.defect_code for d in over] == ["C03"]
    assert len(j.defects) == 9, "임계값 미만도 전부 저장한다 (설계서 3.3)"


def test_normal_when_all_labels_below_threshold():
    j = decide(scores_from_softmax(NAMES, _probs(Undercut=0.79)), threshold=0.80)
    assert j.status == "NORMAL"
    assert not any(d.is_over_threshold for d in j.defects)


def test_composite_can_flag_two_defects_at_once():
    j = decide(
        scores_from_softmax(NAMES, _probs(Porosity_w_Excessive_Penetration=0.9)), threshold=0.80
    )
    assert sorted(d.defect_code for d in j.defects if d.is_over_threshold) == ["C01", "C06"]


def test_missing_images_is_hold_without_defect_rows():
    j = decide(None, threshold=0.80)
    assert j.status == "HOLD"
    assert j.image_score is None
    assert j.defects == []


def test_threshold_is_carried_into_judgement():
    j = decide(ImageScores(labels=dict.fromkeys(DEFECT_CODES, 0.0), anomaly=0.0), threshold=0.6)
    assert j.threshold == 0.6
