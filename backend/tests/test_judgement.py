"""판정 규칙 — 모델·DB 없이 숫자만으로 확인한다.

softmax 11클래스 → 라벨 11개 · 복합 펼치기 · 임계값 · 결측 HOLD · 현장 모델 8클래스 이름 매핑(C10·C11).
"""

from __future__ import annotations

import pytest

from app.services.judgement import (
    DEFECT_CODES,
    ImageScores,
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


def test_labels_cover_all_eleven_codes_in_order():
    s = scores_from_softmax(NAMES, _probs(Good=1.0))
    assert list(s.labels) == list(DEFECT_CODES)
    assert list(DEFECT_CODES.values()) == [f"C{i:02d}" for i in range(1, 12)]
    assert DEFECT_CODES["Missing_Weld"] == "C10" and DEFECT_CODES["Off_Weld"] == "C11"


# 현장 분류 모델(10-30 시연 모델)의 내장 클래스 순서 — ml/field_cls/release/demo_1030/README.md
FIELD_NAMES = {
    0: "burnthrough",
    1: "crack",
    2: "good",
    3: "missing",
    4: "offweld",
    5: "overconvex",
    6: "overlap",
    7: "porosity",
}


def test_field_model_names_map_to_codes_including_c10_c11():
    probs = [0.0] * 8
    probs[3], probs[4], probs[1], probs[2] = 0.5, 0.3, 0.1, 0.1
    s = scores_from_softmax(FIELD_NAMES, probs)
    assert s.labels["Missing_Weld"] == pytest.approx(0.5)
    assert s.labels["Off_Weld"] == pytest.approx(0.3)
    assert s.labels["Crater_Cracks"] == pytest.approx(0.1)
    assert s.anomaly == pytest.approx(0.9), "결함 점수 = 1 − P(good)"
    # Intel 에만 있는 라벨은 0 — 모델에 없는 자리
    assert s.labels["Spatter"] == 0.0 and s.labels["Undercut"] == 0.0
    j = decide(scores_from_softmax(FIELD_NAMES, [0, 0, 0.1, 0.9, 0, 0, 0, 0]), threshold=0.80)
    assert j.status == "DEFECT"
    assert [d.defect_code for d in j.defects if d.is_over_threshold] == ["C10"]
    assert len(j.defects) == 11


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


def test_multilabel_anomaly_is_max_defect_score_not_one_minus_good():
    """트랙 B 멀티라벨(11-27 모델, 5클래스 시그모이드): 점수 합이 1 이 아니라 결함 점수 = 결함 라벨 최댓값."""
    names = {0: "burnthrough", 1: "crack", 2: "good", 3: "overconvex", 4: "porosity"}
    probs = [0.05, 0.62, 0.90, 0.01, 0.33]  # good 0.90 인데 크랙 0.62 — 단일 라벨이면 1−0.90=0.10 이 됐을 것
    s = scores_from_softmax(names, probs, multilabel=True)
    assert s.anomaly == pytest.approx(0.62)
    assert s.labels["Crater_Cracks"] == pytest.approx(0.62) and s.labels["Missing_Weld"] == 0.0
    assert decide(s, threshold=0.5).status == "DEFECT"  # 결함 점수 ≥ k 와 같은 규칙
    assert decide(s, threshold=0.8).status == "NORMAL"
    assert scores_from_softmax(names, probs).anomaly == pytest.approx(0.10)  # 기본(softmax 해석)은 그대로


def test_decide_uses_per_code_thresholds_when_given():
    """11-27 팀장 결정: 결함 코드별 임계값(용락 0.14 · 크랙 0.19 · 과볼록 0.3 · 기공 0.3) — 없는 코드는 공통값."""
    names = {0: "burnthrough", 1: "crack", 2: "good", 3: "overconvex", 4: "porosity"}
    s = scores_from_softmax(names, [0.10, 0.20, 0.95, 0.25, 0.05], multilabel=True)
    per = {"C08": 0.14, "C09": 0.19, "C05": 0.3, "C01": 0.3}
    j = decide(s, threshold=0.8, per_code=per)
    assert {d.defect_code for d in j.defects if d.is_over_threshold} == {"C09"}  # 크랙 0.20 ≥ 0.19 · 용락 0.10 < 0.14 · 과볼록 0.25 < 0.3
    assert j.status == "DEFECT" and j.threshold == 0.8, "inspection.threshold 열에는 공통값이 남는다"
    assert decide(s, threshold=0.8).status == "NORMAL", "코드별 값이 없으면 전부 공통값 0.8"


def test_defect_when_any_label_reaches_threshold():
    j = decide(scores_from_softmax(NAMES, _probs(Undercut=0.85)), threshold=0.80)
    assert j.status == "DEFECT"
    over = [d for d in j.defects if d.is_over_threshold]
    assert [d.defect_code for d in over] == ["C03"]
    assert len(j.defects) == 11, "임계값 미만도 전부 저장한다 (설계서 3.3)"


def test_normal_when_all_labels_below_threshold():
    j = decide(scores_from_softmax(NAMES, _probs(Undercut=0.79)), threshold=0.80)
    assert j.status == "NORMAL"
    assert not any(d.is_over_threshold for d in j.defects)


def test_overlap_is_not_judged_as_defect():
    """오버랩(C04)은 라벨이 그렇더라도 정상 (10-30 팀 결정). 확률은 남기고 기준 초과만 끈다."""
    j = decide(scores_from_softmax(NAMES, _probs(Overlap=0.95)), threshold=0.80)
    assert j.status == "NORMAL"
    c04 = next(d for d in j.defects if d.defect_code == "C04")
    assert c04.probability == pytest.approx(0.95)
    assert not c04.is_over_threshold
    # 다른 결함이 같이 넘으면 그 결함으로 DEFECT
    j2 = decide(scores_from_softmax(NAMES, _probs(Overlap=0.5, Porosity=0.45)), threshold=0.40)
    assert j2.status == "DEFECT"
    assert [d.defect_code for d in j2.defects if d.is_over_threshold] == ["C01"]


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
