import math

import pytest
import torch

from labels import CLASSES, NUM_CLASSES
from metrics import multilabel_f1, multilabel_map


def test_완벽한_예측이면_전부_1():
    targets = torch.zeros(4, NUM_CLASSES)
    targets[0, 0] = 1
    targets[1, 3] = 1
    targets[2, 6] = 1
    targets[3, 9] = 1
    probs = targets * 0.9  # 정답 자리만 0.9, 나머지 0
    result = multilabel_f1(probs, targets, threshold=0.8)
    # 평가셋에 없는 클래스는 예측만 안 하면 무결(1.0) — 만점이 0.27로 캡되지 않는다
    assert result["f1/macro"] == pytest.approx(1.0)
    assert result["f1/micro"] == pytest.approx(1.0)
    assert result[f"f1/{CLASSES[0]}"] == pytest.approx(1.0)


def test_손계산_대조_한_클래스():
    # 클래스0만 보자: 정답 [1,1,0,0], 예측 [1,0,1,0] → TP=1, FP=1, FN=1
    # F1 = 2*1 / (2*1 + 1 + 1) = 0.5
    targets = torch.zeros(4, NUM_CLASSES)
    targets[0, 0] = 1
    targets[1, 0] = 1
    probs = torch.zeros(4, NUM_CLASSES)
    probs[0, 0] = 0.9  # TP
    probs[2, 0] = 0.9  # FP
    result = multilabel_f1(probs, targets, threshold=0.8)
    assert result[f"f1/{CLASSES[0]}"] == pytest.approx(0.5)


def test_복합_라벨_샘플도_클래스별로_따로_집계():
    # 한 샘플에 라벨 2개(Porosity+Excessive_Penetration), 둘 다 맞춤 → 두 클래스 F1=1
    targets = torch.zeros(1, NUM_CLASSES)
    ip = CLASSES.index("Porosity")
    ie = CLASSES.index("Excessive_Penetration")
    targets[0, ip] = 1
    targets[0, ie] = 1
    probs = torch.zeros(1, NUM_CLASSES)
    probs[0, ip] = 0.95
    probs[0, ie] = 0.85
    result = multilabel_f1(probs, targets, threshold=0.8)
    assert result[f"f1/{CLASSES[ip]}"] == pytest.approx(1.0)
    assert result[f"f1/{CLASSES[ie]}"] == pytest.approx(1.0)


def test_부재_클래스의_오탐은_macro를_깎는다():
    # 정답에 없는 클래스의 FP를 무시하면, 카테고리 필터 실행에서 부재 클래스에 오탐을
    # 쏟아내는 낮은 임계값이 sweep에서 만점으로 뽑혀 체크포인트에 박힌다.
    # 분모는 항상 10(고정) — 오탐을 없애 "분모를 줄이는" 게임도 불가능하다
    targets = torch.zeros(4, NUM_CLASSES)
    targets[:, 0] = 1
    probs = torch.zeros(4, NUM_CLASSES)
    probs[:, 0] = 0.9  # 클래스0 전부 정답 → F1=1
    probs[:, 1] = 0.9  # 정답에 없는 클래스1에 전부 오탐 → F1=0으로 포함
    result = multilabel_f1(probs, targets, threshold=0.8)
    # (1.0 + 0.0 + 무결 8클래스×1.0) / 10
    assert result["f1/macro"] == pytest.approx(9 / 10)


def test_부재_클래스_오탐은_비율만큼만_깎인다():
    # 이진 F1이면 오탐 1건에 그 클래스가 1→0으로 절벽 반전해 macro가 1/10씩 요동 —
    # 특이도형 점수(1 - 오탐비율)는 이미지 1장이 sweep·best 선정을 지배하지 못하게 한다
    targets = torch.zeros(4, NUM_CLASSES)
    targets[:, 0] = 1
    probs = torch.zeros(4, NUM_CLASSES)
    probs[:, 0] = 0.9  # 클래스0 전부 정답 → F1=1
    probs[0, 1] = 0.9  # 부재 클래스1에 4장 중 1장만 오탐 → 1 - 1/4 = 0.75
    result = multilabel_f1(probs, targets, threshold=0.8)
    assert result[f"f1/{CLASSES[1]}"] == pytest.approx(0.75)
    assert result["f1/macro"] == pytest.approx((1.0 + 0.75 + 8.0) / 10)


def test_빈_평가셋은_무결로_집계():
    # 정답도 예측도 전혀 없는 퇴화 입력 — 실데이터에선 모든 이미지에 라벨이 있어 불가능.
    # "실수 없음" 관례로 1.0 (0.0으로 두려면 분모가 임계값에 따라 변하는 마스크가 필요해진다)
    targets = torch.zeros(2, NUM_CLASSES)
    probs = torch.zeros(2, NUM_CLASSES)
    result = multilabel_f1(probs, targets)
    assert result["f1/macro"] == pytest.approx(1.0)
    assert result["f1/micro"] == pytest.approx(1.0)


def test_shape_불일치는_에러():
    with pytest.raises(ValueError):
        multilabel_f1(torch.zeros(2, NUM_CLASSES), torch.zeros(3, NUM_CLASSES))
    with pytest.raises(ValueError):
        multilabel_map(torch.zeros(2, NUM_CLASSES), torch.zeros(3, NUM_CLASSES))


def test_완벽한_순위면_AP_1():
    # 클래스0: 양성 2개가 음성 2개보다 전부 높은 확률 → 모든 양성 순위에서 precision=1
    targets = torch.zeros(4, NUM_CLASSES)
    targets[0, 0] = 1
    targets[1, 0] = 1
    probs = torch.zeros(4, NUM_CLASSES)
    probs[:, 0] = torch.tensor([0.9, 0.8, 0.3, 0.1])
    result = multilabel_map(probs, targets)
    assert result[f"ap/{CLASSES[0]}"] == pytest.approx(1.0)
    # 나머지 9클래스는 양성이 없어 nan → macro(map)는 클래스0만으로 1.0
    assert result["map"] == pytest.approx(1.0)


def test_손계산_대조_AP_한_클래스():
    # 클래스0 확률 내림차순: 0.9(양성), 0.8(음성), 0.7(양성), 0.1(음성)
    # 양성 순위 1·3에서 precision = 1/1, 2/3 → AP = (1 + 2/3) / 2 = 5/6
    targets = torch.zeros(4, NUM_CLASSES)
    targets[0, 0] = 1
    targets[2, 0] = 1
    probs = torch.zeros(4, NUM_CLASSES)
    probs[:, 0] = torch.tensor([0.9, 0.8, 0.7, 0.1])
    result = multilabel_map(probs, targets)
    assert result[f"ap/{CLASSES[0]}"] == pytest.approx(5 / 6)


def test_양성_없는_클래스는_nan이고_map에서_제외():
    # F1의 부재 클래스 특이도형 점수 관례를 가져오면 map 절대값이 부풀어 비교 불가 — nan 제외
    targets = torch.zeros(4, NUM_CLASSES)
    targets[0, 0] = 1
    probs = torch.zeros(4, NUM_CLASSES)
    probs[0, 0] = 0.9
    probs[:, 1] = 0.7  # 부재 클래스1에 높은 확률을 줘도 AP는 정의 불가(nan)
    result = multilabel_map(probs, targets)
    assert math.isnan(result[f"ap/{CLASSES[1]}"])
    assert result["map"] == pytest.approx(1.0)  # 클래스0(AP=1)만 평균에 포함


def test_전_클래스_양성_없으면_map도_nan():
    result = multilabel_map(torch.zeros(2, NUM_CLASSES), torch.zeros(2, NUM_CLASSES))
    assert math.isnan(result["map"])


def test_임계값_sweep_전구간_동률이면_기본값_08에_수렴():
    from labels import DEFAULT_THRESHOLD
    from metrics import sweep_threshold

    # 학습 초기: 모든 임계값에서 macro가 동률 → 최저 임계값(0.05)이 아니라
    # 기본값 0.8이 선택되어야 한다 (0.05가 체크포인트에 박히면 전부 결함 오판)
    targets = torch.zeros(4, NUM_CLASSES)
    targets[0, 1] = 1
    probs = torch.zeros(4, NUM_CLASSES)  # 아무것도 못 맞힘
    best_thr, _ = sweep_threshold(probs, targets)
    assert best_thr == pytest.approx(DEFAULT_THRESHOLD)


def test_뷰_결합_같은_그룹은_확률과_라벨을_평균낸다():
    from metrics import combine_views

    probs = torch.tensor([[0.2, 0.8], [0.4, 0.6], [0.9, 0.1]])
    targets = torch.tensor([[0.0, 1.0], [0.0, 1.0], [1.0, 0.0]])
    c_probs, c_targets = combine_views(probs, targets, [0, 0, 1])
    assert c_probs.shape == (2, 2)
    assert torch.allclose(c_probs[0], torch.tensor([0.3, 0.7]))
    assert torch.allclose(c_probs[1], torch.tensor([0.9, 0.1]))
    assert torch.equal(c_targets[0], torch.tensor([0.0, 1.0]))
    assert torch.equal(c_targets[1], torch.tensor([1.0, 0.0]))


def test_뷰_결합_그룹_내_라벨이_다르면_에러():
    from metrics import combine_views

    probs = torch.zeros(2, 2)
    targets = torch.tensor([[1.0, 0.0], [0.0, 1.0]])  # 같은 그룹인데 라벨이 다름 — 데이터 버그
    with pytest.raises(ValueError):
        combine_views(probs, targets, [0, 0])


def test_임계값_sweep():
    from metrics import sweep_threshold

    # 확률이 0.5 근처로 눌린 상황(pos_weight 캘리브레이션 왜곡 흉내):
    # 정답 클래스 확률 0.6, 오답 0.2 → 임계값 0.8은 전부 놓치고, 0.5 근처가 최적
    targets = torch.zeros(4, NUM_CLASSES)
    targets[0, 1] = 1
    targets[1, 2] = 1
    targets[2, 5] = 1
    targets[3, 7] = 1
    probs = torch.full((4, NUM_CLASSES), 0.2)
    for i, c in [(0, 1), (1, 2), (2, 5), (3, 7)]:
        probs[i, c] = 0.6
    best_thr, best_scores = sweep_threshold(probs, targets)
    assert 0.2 < best_thr <= 0.6
    assert best_scores["f1/macro"] == pytest.approx(1.0)
    # 고정 0.8이었다면 정답 4클래스 전부 미검출 (부재 6클래스 무결 1.0만 남음)
    assert multilabel_f1(probs, targets, threshold=0.8)["f1/macro"] == pytest.approx(6 / 10)
