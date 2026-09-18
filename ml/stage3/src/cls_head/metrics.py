"""다중 라벨 분류 평가 — 클래스별 F1 + macro/micro (명세서 B-6).

ultralytics의 ClassifyMetrics는 단일 라벨(top1/top5) 전용이라 쓸 수 없어 직접 계산한다.
sigmoid 확률에 임계값을 걸어 예측을 0/1로 만든 뒤 클래스별 TP/FP/FN을 센다.
"""
from __future__ import annotations

import math

import torch

from labels import CLASSES, DEFAULT_THRESHOLD

# 지표 공식 버전 — best_macro는 같은 버전·같은 카테고리 구성끼리만 비교 가능하다.
# 체크포인트에 기록되고, train.py가 재개·best 시딩 시 대조한다 (무표식 비교 금지).
# 1(구버전, 체크포인트에 미기록): support 마스크 macro.
# 2: 고정 분모 10 + 부재 클래스는 특이도형 점수(1 - 오탐비율).
METRIC_VERSION = 2


def multilabel_f1(
    probs: torch.Tensor, targets: torch.Tensor, threshold: float = DEFAULT_THRESHOLD
) -> dict[str, float]:
    """클래스별 F1과 macro/micro 평균을 계산한다.

    macro는 10클래스 전체 평균(고정 분모)이다. 정답에 없는(부재) 클래스는 특이도형
    점수 1-오탐비율로 집계한다(무예측이면 1.0) — 이 정식화가 네 가지 왜곡을 없앤다:
    (1) 부재 클래스를 0으로 섞으면 스모크(일부 카테고리)에서 만점이 0.27로 캡되고,
    (2) 부재 클래스를 아예 제외하면 오탐(FP)을 쏟아내는 임계값이 sweep에서 만점이 되고,
    (3) "등장·예측 있는 클래스만" 마스크는 분모가 임계값에 따라 변해 sweep이 실클래스
    F1을 희생해 분모를 줄이는 쪽을 고를 수 있고,
    (4) 부재 클래스에 이진 F1을 쓰면 오탐 1건에 1→0 절벽 반전이라 macro가 1/10씩
    요동해 sweep·best 선정이 이미지 1장에 좌우된다.
    전 클래스가 정답에 등장하는 전체 10클래스 실행에서는 어느 방식이든 같은 값이다.
    주의: 카테고리 필터(스모크) 실행의 macro는 부재 클래스 점수가 섞여 절대값이 높게
    나온다 — 같은 카테고리 구성·같은 METRIC_VERSION끼리만 비교할 것.

    Args:
        probs: (N, 10) sigmoid 확률
        targets: (N, 10) multi-hot 정답
        threshold: 이 값 이상이면 예측=1

    Returns:
        {"f1/클래스명": ..., "f1/macro": ..., "f1/micro": ...}
    """
    if probs.shape != targets.shape:
        raise ValueError(
            f"shape 불일치: probs {tuple(probs.shape)} vs targets {tuple(targets.shape)}"
        )
    preds = (probs >= threshold).float()
    targets = targets.float()

    tp = (preds * targets).sum(0)  # 클래스별
    fp = (preds * (1 - targets)).sum(0)
    fn = ((1 - preds) * targets).sum(0)

    # 정답이 있는 클래스: 표준 F1 = 2TP / (2TP + FP + FN).
    # 부재 클래스(tp+fn=0): 이진 F1은 오탐 1건에 1→0 절벽이라 특이도형 점수로 부드럽게.
    absent = (tp + fn) == 0
    denom = (2 * tp + fp + fn).clamp(min=1e-12)
    f1_per_class = torch.where(absent, 1.0 - fp / max(targets.shape[0], 1), 2 * tp / denom)

    result = {f"f1/{name}": f1_per_class[i].item() for i, name in enumerate(CLASSES)}
    result["f1/macro"] = f1_per_class.mean().item()
    micro_denom = (2 * tp + fp + fn).sum().item()
    # micro도 같은 관례: 정답·예측이 모두 빈 퇴화 입력(실데이터에선 불가능)은 무결=1.0
    result["f1/micro"] = (2 * tp.sum().item() / micro_denom) if micro_denom > 0 else 1.0
    return result


def sweep_threshold(
    probs: torch.Tensor, targets: torch.Tensor, step: float = 0.05
) -> tuple[float, dict[str, float]]:
    """검증셋에서 macro F1이 최대가 되는 임계값을 고른다 (B-6 측정 방법).

    pos_weight를 쓰면 확률이 부풀어 고정 0.8이 실제 확신도와 어긋나므로,
    운용 임계값은 여기서 고른 값을 체크포인트에 기록해 쓴다.
    """
    best_threshold, best_scores = None, None
    t = step
    while t < 1.0:
        thr = round(t, 2)
        scores = multilabel_f1(probs, targets, threshold=thr)
        # 동률이면 기본 임계값(0.8)에 가까운 쪽을 고른다 — 학습 초기처럼 전 구간 F1이
        # 같을 때(예: 전부 0) 최저 임계값 0.05가 뽑혀 체크포인트에 박히는 것을 방지.
        better = (
            best_scores is None
            or scores["f1/macro"] > best_scores["f1/macro"]
            or (
                scores["f1/macro"] == best_scores["f1/macro"]
                and abs(thr - DEFAULT_THRESHOLD) < abs(best_threshold - DEFAULT_THRESHOLD)
            )
        )
        if better:
            best_threshold, best_scores = thr, scores
        t += step
    return best_threshold, best_scores


def combine_views(
    probs: torch.Tensor, targets: torch.Tensor, groups: list[int]
) -> tuple[torch.Tensor, torch.Tensor]:
    """이미지별 확률을 같은 샘플(그룹)끼리 평균해 샘플 단위로 합친다 — 뷰 결합 보조 지표(B-6).

    평가 단위는 여전히 이미지 1장이 기본이다(B-6) — 이 결합은 "샘플 5장을 같이 보면
    나아지는가"를 보는 보조 지표로만 쓴다. 그룹(=하나의 샘플)의 이미지는 라벨이 전부
    같아야 하므로(category_to_multihot이 샘플 단위로 한 번만 계산됨) 다르면 데이터 버그다.
    """
    groups_t = torch.tensor(groups)
    unique = sorted(set(groups))
    combined_probs = torch.zeros(len(unique), probs.shape[1])
    combined_targets = torch.zeros(len(unique), targets.shape[1])
    for out_i, g in enumerate(unique):
        mask = groups_t == g
        combined_probs[out_i] = probs[mask].mean(dim=0)
        group_targets = targets[mask]
        if not torch.all(group_targets == group_targets[0]):
            raise ValueError(
                f"샘플(그룹 {g})의 이미지들이 서로 다른 라벨을 가짐 — 데이터 버그로 의심됨"
            )
        combined_targets[out_i] = group_targets[0]
    return combined_probs, combined_targets


def multilabel_map(probs: torch.Tensor, targets: torch.Tensor) -> dict[str, float]:
    """클래스별 Average Precision과 macro 평균(mAP)을 계산한다.

    조원의 별도 실험이 mAP를 순위 지표로 쓰고 있어 비교용으로 추가 — sklearn 등
    새 의존성 없이 torch만으로 average_precision_score와 같은 값을 낸다.
    양성이 없는 클래스는 AP가 정의되지 않아 nan으로 두고 macro에서 제외한다
    (F1의 부재 클래스 특이도형 점수는 임계값 기반 관례라 순위 지표인 AP엔 맞지 않는다).

    Args:
        probs: (N, 10) sigmoid 확률
        targets: (N, 10) multi-hot 정답

    Returns:
        {"ap/클래스명": ..., "map": ...} (양성 없는 클래스의 ap는 nan)
    """
    if probs.shape != targets.shape:
        raise ValueError(
            f"shape 불일치: probs {tuple(probs.shape)} vs targets {tuple(targets.shape)}"
        )
    targets = targets.float()

    ap_per_class: list[float] = []
    for i in range(len(CLASSES)):
        n_pos = targets[:, i].sum()
        if n_pos == 0:
            ap_per_class.append(float("nan"))
            continue
        # 동점 확률의 정렬 순서는 argsort 구현에 따를 뿐이지만, 같은 입력이면
        # 같은 순서라 결과는 일관된다 (연속 확률이라 실데이터 동점은 드묾).
        order = torch.argsort(probs[:, i], descending=True)
        hits = targets[order, i]
        ranks = torch.arange(1, hits.numel() + 1, dtype=hits.dtype, device=hits.device)
        precision = torch.cumsum(hits, 0) / ranks
        ap_per_class.append(((precision * hits).sum() / n_pos).item())

    result = {f"ap/{name}": ap_per_class[i] for i, name in enumerate(CLASSES)}
    defined = [ap for ap in ap_per_class if not math.isnan(ap)]
    result["map"] = sum(defined) / len(defined) if defined else float("nan")
    return result
