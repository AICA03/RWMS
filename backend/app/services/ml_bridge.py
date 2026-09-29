"""이미지 채널 연결점 — 사진을 모델에 넣고 판정을 돌려준다.

**모델은 백엔드 프로세스 안에서 돈다** (2026-09-28 결정, 방법 A). 서버가 뜰 때
`MODEL_WEIGHTS` 의 `.pt` 를 한 번 올리고, 요청마다 이 프로세스가 직접 추론한다.
나중에 추론 서버를 따로 두게 되면 이 파일의 `Classifier` 만 HTTP 호출로 바꾸면
된다 — `app/api/inspections.py` 는 `ChannelResult` 모양만 본다.

`MODEL_WEIGHTS` 가 없으면 **더미**다. 모델 없이도 API 배선을 만질 수 있게 항상
판단 보류(HOLD)를 돌려주고 그 이유를 `note` 에 적는다.

판정 규칙(복합 펼치기 · 5장 평균 · 임계값)은 `judgement.py` 에 있다. 여기는
이미지 읽기와 모델 호출만 한다. 입력 변환은 학습과 같다 —
`Resize((높이, 너비))` + `ToTensor` (0~1, 정규화 없음). ml/src/transforms.py 의
`native` 모드다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, Sequence

import app.env  # noqa: F401 — .env 를 먼저 올린다
from app.env import env
from app.services.judgement import (
    DEFECT_NAMES,
    DefectProbability,
    average_scores,
    decide,
    scores_from_softmax,
)

__all__ = ["DEFECT_NAMES", "ChannelResult", "DefectProbability", "classify_image"]

# 가중치 경로. 김대호 채택 조건 yolo26l-cls × 480×224 × last.pt (29차).
MODEL_WEIGHTS: str | None = env("MODEL_WEIGHTS")
# 입력 크기 "높이x너비". 학습과 같아야 한다.
MODEL_IMGSZ = env("MODEL_IMGSZ", "224x480")
MODEL_DEVICE = env("MODEL_DEVICE", "cpu")
# 표시 임계값. 팀 미확정이라 환경 변수로 연다 (설계서 inspection.threshold 기본값 0.800).
DISPLAY_THRESHOLD = float(env("DISPLAY_THRESHOLD", "0.80"))
# 가중치가 없을 때의 더미 방식. "hold"(기본) 는 항상 판단 보류, "category" 는 원본 정답 라벨에서
# 그럴듯한 확률을 지어낸다 (scripts/make_demo_inspections.py 와 같은 규칙). 시연 영상용이며
# **모델 결과가 아니다** — 성능 근거로 쓰면 안 된다 (BR-13).
MODEL_STUB = env("MODEL_STUB", "hold")


@dataclass
class ChannelResult:
    """이미지 채널 판정 1건 — `inspection` 의 image_* 컬럼과 `inspection_defect` 행들."""

    status: str  # NORMAL | DEFECT | HOLD
    image_score: float | None
    threshold: float | None
    is_stub: bool
    defects: list[DefectProbability] = field(default_factory=list)
    note: str | None = None


class Classifier(Protocol):
    """모델 어댑터. 테스트는 가짜를, 운영은 `YoloClassifier` 를 끼운다."""

    names: dict[int, str]

    def predict(self, paths: Sequence[Path]) -> list[list[float]]:
        """이미지마다 softmax 한 줄 (모델 클래스 순서)."""


class YoloClassifier:
    """ultralytics 분류 모델. torch·ultralytics 는 여기서만 import 한다."""

    def __init__(self, weights: str, imgsz: str, device: str) -> None:
        import torch
        from torchvision import transforms as T
        from ultralytics import YOLO

        height, width = (int(v) for v in imgsz.lower().split("x"))
        self._torch = torch
        self._device = torch.device(device)
        yolo = YOLO(weights)
        self.names = {int(k): str(v) for k, v in yolo.names.items()}
        self._model = yolo.model.float().to(self._device).eval()
        self._transform = T.Compose([T.Resize((height, width)), T.ToTensor()])

    def predict(self, paths: Sequence[Path]) -> list[list[float]]:
        from PIL import Image

        tensors = []
        for p in paths:
            with Image.open(p) as im:
                tensors.append(self._transform(im.convert("RGB")))
        batch = self._torch.stack(tensors).to(self._device)
        with self._torch.no_grad():
            out = self._model(batch)
            if isinstance(out, (list, tuple)):
                out = out[0]
            if out.min() < 0 or out.max() > 1:
                out = out.softmax(1)  # 버전에 따라 로짓이 나온다 (ml/src/evaluate_cls.py)
        return out.cpu().tolist()


_classifier: Classifier | None = None


def _get_classifier() -> Classifier | None:
    """가중치가 설정돼 있으면 한 번만 올려 둔다. 없으면 None (더미)."""
    global _classifier
    if _classifier is None and MODEL_WEIGHTS:
        _classifier = YoloClassifier(MODEL_WEIGHTS, MODEL_IMGSZ, MODEL_DEVICE)
    return _classifier


def _stub_by_category(category: str | None, seed_key: str) -> ChannelResult:
    """정답 라벨에서 확률을 지어낸다. 같은 샘플이면 같은 값 (시드 고정, BR-09)."""
    import random

    from app.services.judgement import DEFECT_CODES, ImageScores

    composite = {"Porosity_w_Excessive_Penetration": ("Porosity", "Excessive_Penetration")}
    present = composite.get(category or "", (category,))
    rng = random.Random(seed_key)
    labels = {
        name: round(rng.uniform(0.82, 0.985), 4)
        if name in present
        else round(rng.uniform(0.005, 0.22), 4)
        for name in DEFECT_CODES
    }
    j = decide(ImageScores(labels=labels, anomaly=max(labels.values())), DISPLAY_THRESHOLD)
    return ChannelResult(
        status=j.status,
        image_score=j.image_score,
        threshold=j.threshold,
        is_stub=True,
        defects=list(j.defects),
        note="MODEL_STUB=category — 정답 라벨에서 지어낸 확률. 모델 결과 아님",
    )


def classify_image(image_paths: Sequence[Path], category_hint: str | None = None) -> ChannelResult:
    """샘플의 이미지(최대 5장)로 이미지 채널을 판정한다.

    `category_hint` 는 더미 방식 "category" 에서만 쓴다. 실제 모델은 보지 않는다.
    """
    model = _get_classifier()
    if model is None and MODEL_STUB == "category" and image_paths:
        return _stub_by_category(category_hint, str(image_paths[0]))
    if model is None:
        return ChannelResult(
            status="HOLD",
            image_score=None,
            threshold=None,
            is_stub=True,
            note="ML 모델 미연결 — MODEL_WEIGHTS 가 없다. 가중치(last.pt) 경로를 설정하면 실제 판정.",
        )
    if not image_paths:
        j = decide(None, DISPLAY_THRESHOLD)
        return ChannelResult(
            status=j.status,
            image_score=None,
            threshold=j.threshold,
            is_stub=False,
            note="이미지 없음 — image_missing 처리 대상",
        )
    rows = model.predict(list(image_paths))
    per_image = [scores_from_softmax(model.names, row) for row in rows]
    j = decide(average_scores(per_image), DISPLAY_THRESHOLD)
    return ChannelResult(
        status=j.status,
        image_score=j.image_score,
        threshold=j.threshold,
        is_stub=False,
        defects=list(j.defects),
    )
