"""이미지 채널 연결점 — 사진을 모델에 넣고 판정을 돌려준다.

**모델은 백엔드 프로세스 안에서 돈다** (2026-09-28 결정, 방법 A). 서버가 뜰 때
`MODEL_WEIGHTS` 의 `.pt` 를 한 번 올리고, 요청마다 이 프로세스가 직접 추론한다.
나중에 추론 서버를 따로 두게 되면 이 파일의 `Classifier` 만 HTTP 호출로 바꾸면
된다 — `app/api/inspections.py` 는 `ChannelResult` 모양만 본다.

`MODEL_WEIGHTS` 가 없으면 **더미**다. 모델 없이도 API 배선을 만질 수 있게 항상
판단 보류(HOLD)를 돌려주고 그 이유를 `note` 에 적는다.

판정 규칙(복합 펼치기 · 임계값)은 `judgement.py` 에 있다. 여기는 이미지 읽기와
모델 호출만 한다. **판정 단위는 사진 1장**이다 (2026-09-29). 입력 변환은 학습과 같아야
하며 모델 계열(`MODEL_CHAIN`)마다 다르다.

- `intel` — Intel 11클래스 모델. `Resize((높이, 너비))` + `ToTensor` (0~1, 정규화 없음).
  ml/src/transforms.py 의 `native` 모드다.
- `field` — 현장 비드 분류 모델. EXIF 회전 → (바운딩 박스 모델이 있으면) 박스 폭 + 편측 50px · 4:3 크롭 →
  입력 규격(`FIELD_INPUT`)으로 리사이즈 → 분류. 규격은 가중치 README 를 따른다:
    "800"(demo_1030, 10-30 시연, 8클래스) — 800×800 왜곡(BILINEAR) → predict(imgsz=800)
    "1493x1120"(rectS1120_1103, 11-03, 7클래스) — 4:3 비왜곡 직사각 → Resize→ToTensor→forward 직접
      (predict 는 정사각 CenterCrop 이라 쓰면 안 된다 — infer_field_rect.py)
    "1493x1120" + `FIELD_OUTPUT=sigmoid`(v11_811_Bocaug2nocrop_1127, 11-27, 5클래스 · 트랙 B 멀티라벨) — 같은 직사각
      입력이지만 BCE 로 학습한 모델이라 softmax(out[0]) 를 버리고 로짓(out[1])에 시그모이드를 씌운다. 결함 점수 =
      결함 라벨 점수의 최댓값 (ml/field_cls/release/v11_811_Boc6_1113/infer_field_multilabel.py 와 같은 경로)
  `.pt` 에 전처리가 남지 않아 어기면 다른 모델이 된다. 바운딩 박스 가중치가 없으면 사진이
  이미 4:3 크롭본(dataset_vN 규격)이라고 보고 그대로 리사이즈한다.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, Sequence

import app.env  # noqa: F401 — .env 를 먼저 올린다
from app.env import env
from app.services.judgement import (
    DEFECT_NAMES,
    DefectProbability,
    decide,
    scores_from_softmax,
)

__all__ = ["DEFECT_NAMES", "ChannelResult", "DefectProbability", "classify_image"]

_REPO_ROOT = Path(__file__).resolve().parents[3]


def _weights_path(value: str | None) -> str | None:
    """가중치 경로. 상대 경로는 저장소 루트 기준이다 — 시연 가중치가 깃에 있어(11-02,
    `model/field_cls_demo_1030/`) `.env.example` 값 그대로 pull 뒤 바로 뜬다. uvicorn 을 backend/ 에서
    띄우므로 CWD 기준이면 어긋난다."""
    if value and not Path(value).is_absolute():
        return str(_REPO_ROOT / value)
    return value


MODEL_WEIGHTS: str | None = _weights_path(env("MODEL_WEIGHTS"))
FIELD_IMGSZ = 800  # demo_1030 정사각 학습 해상도 — 고정
BBOX_IMGSZ = 480  # 바운딩 박스 채택본 규칙 — 고정
CROP_MARGIN_PX, CROP_BETA = (
    50,
    -0.02,
)  # 크롭 편측 여백(회전 반영 원본 px · 11/4 팀장 결정) · 세로 오프셋(박스 높이 배수)
# 모델 계열 = 입력 체인. "intel"(기본, Intel 11클래스 224×480) 또는 "field"(현장 8클래스 800²).
# 스트림 시연이 흘리는 샘플 풀도 이 값으로 고른다 (services/stream.py).
MODEL_CHAIN = env("MODEL_CHAIN", "intel")
# intel 입력 크기 "높이x너비". 학습과 같아야 한다.
MODEL_IMGSZ = env("MODEL_IMGSZ", "224x480")
MODEL_DEVICE = env("MODEL_DEVICE", "cpu")
# field 전용. 비드 바운딩 박스 검출 가중치(10/25 채택본 v4_s480_e30_seed2026_last.pt). 없으면
# 사진을 이미 4:3 크롭본으로 본다.
BBOX_WEIGHTS: str | None = _weights_path(env("BBOX_WEIGHTS"))


def _field_input(value: str) -> tuple[int, int] | None:
    """field 분류 입력. "800"(기본) 은 정사각 왜곡 800² (demo_1030) 이라 None, "1493x1120" 처럼 "너비x높이" 면
    4:3 비왜곡 직사각(rectS, 11-03 묶음) — 이때는 ultralytics predict 를 쓰지 않고 직접 forward 한다."""
    v = value.lower().strip()
    if "x" not in v:
        if int(v) != FIELD_IMGSZ:
            raise ValueError(f"정사각 입력은 {FIELD_IMGSZ} 고정이다: FIELD_INPUT={value!r}")
        return None
    w, h = (int(t) for t in v.split("x"))
    return w, h


# field 전용. 가중치 README 의 입력 규격 그대로 — demo_1030 은 "800", rectS1120_1103 은 "1493x1120".
FIELD_INPUT = env("FIELD_INPUT", "800")
# 현장 모델 출력 해석 — 가중치와 짝이 맞아야 한다. "softmax"(기본 · 단일 라벨: demo_1030 · rectS1120_1103) 또는
# "sigmoid"(트랙 B 멀티라벨 · 11-27: BCE 로 학습해 softmax 쪽은 뜻이 없고 로짓에 시그모이드를 씌운다). 검사는 FieldClassifier.
FIELD_OUTPUT = env("FIELD_OUTPUT", "softmax")
# 표시 임계값. 팀 미확정이라 환경 변수로 연다 (설계서 inspection.threshold 기본값 0.800).
DISPLAY_THRESHOLD = float(env("DISPLAY_THRESHOLD", "0.80"))


def _parse_thresholds(value: str) -> dict[str, float]:
    """`"C08=0.14,C09=0.19,C05=0.3,C01=0.3"` → {코드: 임계값}. 빈 값이면 {}. 모르는 코드·0~1 밖은 ValueError(기동 때 바로 멈춘다)."""
    out: dict[str, float] = {}
    for item in filter(None, (s.strip() for s in value.split(","))):
        code, _, num = item.partition("=")
        code = code.strip().upper()
        if code not in DEFECT_NAMES:
            raise ValueError(f"DISPLAY_THRESHOLDS 의 코드를 모른다: {code!r} (C01~C11)")
        k = float(num)
        if not 0.0 <= k <= 1.0:
            raise ValueError(f"DISPLAY_THRESHOLDS 의 {code} 값이 0~1 밖이다: {num!r}")
        out[code] = k
    return out


# 결함 코드별 임계값 (11-27 팀장 결정 — 노션 11/26 클래스별 값: 용락 C08 0.14 · 크랙 C09 0.19 · 과볼록 C05 0.3 · 기공 C01 0.3).
# 백엔드에 공정별 임계값 저장 기능이 생기기 전까지의 설정값이다. 적힌 코드는 이 값으로, 없는 코드는 DISPLAY_THRESHOLD 로 가른다.
# 화면(api/settings.py)도 같은 값을 읽어 "기준" 선을 그린다.
DISPLAY_THRESHOLDS: dict[str, float] = _parse_thresholds(env("DISPLAY_THRESHOLDS", ""))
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
    """모델 어댑터. 테스트는 가짜를, 운영은 `YoloClassifier`·`FieldClassifier` 를 끼운다."""

    names: dict[int, str]

    def predict(self, paths: Sequence[Path]) -> list[list[float] | None]:
        """이미지마다 클래스 점수 한 줄 (모델 클래스 순서 · softmax 또는 시그모이드 — `FIELD_OUTPUT`). 입력을 만들 수 없는 장은 None."""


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


# ── 현장 모델 입력 체인 ─────────────────────────────────────────────
# 아래 함수는 ml/field_cls/release/demo_1030/infer_field_demo.py · rectS1120_1103/infer_field_rect.py 와 같다
# (김대호). 크롭 규칙 원본은 ml/field_dataset/prefill_boxes.py, 왜곡 사본 원본은 ml/field_cls/make_stretch_copies.py.
# Drive 수신함(services/drive_inbox.py)이 비드별로 이미 잘라 둔 사진의 폴더. 이 아래 사진은 박스를 다시 찾지 않는다
CROPPED_DIR = "uploads"
# 이미 4:3 으로 잘린 사진이 놓이는 폴더 이름 — 수신함의 `uploads/<부품>/` 과 dataset_vN 의 `<분할>/images/`
# (load_field.py, 라벨러 크롭본). 바운딩 박스 가중치가 켜져 있어도 이 사진들은 다시 자르지 않는다 (11-12)
CROPPED_DIRS = frozenset({CROPPED_DIR, "images"})


def derive_crop_n(box_xyxyn: Sequence[float], width: int, height: int) -> list[float]:
    """예측 박스(정규화 xyxy) → 라벨러식 4:3 크롭 [x, y, w, h] (0~1). ml/field_dataset/prefill_boxes.derive_crop_n 그대로 —
    크롭 폭 = 박스 폭 + 편측 50px(원본 px 기준 더하기, 11/4 팀장 결정 · 종전 ×1.047 폐지) · 세로 오프셋 −0.02bh."""
    bx, by = box_xyxyn[0], box_xyxyn[1]
    bw, bh = box_xyxyn[2] - box_xyxyn[0], box_xyxyn[3] - box_xyxyn[1]
    cw = min(bw + 2 * CROP_MARGIN_PX / width, 1.0)
    ch = min((cw * width) * 3 / 4 / height, 1.0)
    ccx = bx + bw / 2
    ccy = by + bh / 2 + CROP_BETA * bh
    x0 = min(max(ccx - cw / 2, 0.0), 1.0 - cw)
    y0 = min(max(ccy - ch / 2, 0.0), 1.0 - ch)
    return [round(x0, 4), round(y0, 4), round(cw, 4), round(ch, 4)]


def crop_image(im, crop_n: Sequence[float]):
    """dataset_vN 생성기와 같은 픽셀 경계: round(비율 × 원본 크기)."""
    width, height = im.size
    x, y, w, h = crop_n
    return im.crop(
        (round(x * width), round(y * height), round((x + w) * width), round((y + h) * height))
    )


def stretch_square(im, side: int = FIELD_IMGSZ):
    """4:3 크롭 → 정사각 왜곡 리사이즈. 정사각이라야 ultralytics 기본 CenterCrop 이 무효가 된다."""
    from PIL import Image

    return im.resize((side, side), Image.BILINEAR)


def select_bead_box(bb_model, im, device: str):
    """바운딩 박스 채택본 규칙: conf 0.01 전체 풀에서 이미지 중심에 가장 가까운 박스 1개 (정규화 xyxy).
    없으면 None."""
    r = bb_model.predict(im, imgsz=BBOX_IMGSZ, conf=0.01, device=device, verbose=False)[0]
    pool = [list(b) for b in r.boxes.xyxyn.tolist()]
    if not pool:
        return None
    return min(
        pool,
        key=lambda b: ((b[0] + b[2]) / 2 - 0.5) ** 2 + ((b[1] + b[3]) / 2 - 0.5) ** 2,
    )


def bead_box(im) -> list[float] | None:
    """사진 한 장의 비드 박스 1개(정규화 xyxy) — 판정 경로와 같은 채택 규칙(`select_bead_box`).
    박스를 못 찾으면 None. 바운딩 박스 모델이 없으면 RuntimeError (Drive 수신함이 원본 사진을 자를 때 쓴다, 11-11)."""
    clf = _get_classifier()
    bb = getattr(clf, "_bb", None)
    if bb is None:
        raise RuntimeError("바운딩 박스 모델이 없습니다 (BBOX_WEIGHTS)")
    return select_bead_box(bb, im, MODEL_DEVICE)


class FieldClassifier:
    """현장 비드 분류 모델(yolo11n-cls). 입력 두 가지:
    - 정사각 800² 왜곡(demo_1030, `rect=None`): ultralytics `predict` — 정사각이라 기본 CenterCrop 이 무효
    - 4:3 비왜곡 직사각(rectS1120_1103, `rect=(1493, 1120)`): `predict` 를 쓰면 CenterCrop 이 양옆을 잘라 다른
      모델이 되므로 Resize→ToTensor→forward 를 직접 한다 (infer_field_rect.classify 와 같은 경로).
    - 트랙 B 멀티라벨(v11_811_Bocaug2nocrop_1127, `output="sigmoid"`): 직사각 경로에서 로짓(out[1])에 시그모이드
      (infer_field_multilabel.classify 와 같은 경로). 정사각 predict 경로는 softmax 확률만 주므로 함께 쓸 수 없다."""

    _output = (
        "softmax"  # 기본 해석. 테스트는 __init__ 없이 인스턴스를 만들므로 클래스 기본값을 둔다
    )

    def __init__(
        self,
        weights: str,
        device: str,
        bbox_weights: str | None = None,
        rect: tuple[int, int] | None = None,
        output: str = "softmax",
    ) -> None:
        from ultralytics import YOLO

        if output not in ("softmax", "sigmoid"):
            raise ValueError(f"FIELD_OUTPUT 은 softmax 또는 sigmoid 다: {output!r}")
        if output == "sigmoid" and rect is None:
            raise ValueError(
                "FIELD_OUTPUT=sigmoid 는 직사각 입력(FIELD_INPUT=너비x높이)에서만 쓴다"
            )
        self._device = device
        self._cls = YOLO(weights)
        self.names = {int(k): str(v) for k, v in self._cls.names.items()}
        self._bb = YOLO(bbox_weights) if bbox_weights else None
        self._rect = rect
        self._output = output

    def _forward_rect(self, im) -> list[float]:
        """infer_field_rect.classify 그대로: Resize((H, W)) → ToTensor → model forward. 출력은 (확률, 로짓) 튜플 —
        softmax 모델은 확률(out[0]), 멀티라벨 모델은 로짓(out[1])에 시그모이드."""
        import torch
        from torchvision import transforms as T

        width, height = self._rect
        tf = T.Compose([T.Resize((height, width)), T.ToTensor()])
        dev = torch.device(self._device if self._device == "cpu" else f"cuda:{self._device}")
        net = self._cls.model.eval().to(dev)
        with torch.no_grad():
            out = net(tf(im).unsqueeze(0).to(dev))
        if self._output == "sigmoid":
            if not isinstance(out, (list, tuple)) or len(out) < 2:
                raise RuntimeError(
                    "멀티라벨 모델 출력에 로짓(out[1])이 없다 — ultralytics 버전을 확인한다"
                )
            return [float(v) for v in torch.sigmoid(out[1])[0].cpu().tolist()]
        if isinstance(out, (list, tuple)):
            out = out[0]
        return [float(v) for v in out[0].cpu().tolist()]

    def predict(self, paths: Sequence[Path]) -> list[list[float] | None]:
        from PIL import Image, ImageOps

        rows: list[list[float] | None] = []
        for p in paths:
            with Image.open(p) as f:
                im = ImageOps.exif_transpose(f).convert("RGB")
            if self._bb is not None and not CROPPED_DIRS & set(Path(p).parts):
                box = select_bead_box(self._bb, im, self._device)
                if box is None:
                    rows.append(None)  # 사람이 박스를 그려야 하는 사진 — 여기서는 판단 보류
                    continue
                im = crop_image(im, derive_crop_n(box, *im.size))
            if self._rect is not None:
                rows.append(self._forward_rect(im))
                continue
            res = self._cls.predict(
                stretch_square(im), imgsz=FIELD_IMGSZ, device=self._device, verbose=False
            )[0]
            rows.append([float(v) for v in res.probs.data.tolist()])
        return rows


_classifier: Classifier | None = None


def _get_classifier() -> Classifier | None:
    """가중치가 설정돼 있으면 한 번만 올려 둔다. 없으면 None (더미)."""
    global _classifier
    if _classifier is None and MODEL_WEIGHTS:
        if MODEL_CHAIN == "field":
            _classifier = FieldClassifier(
                MODEL_WEIGHTS,
                MODEL_DEVICE,
                BBOX_WEIGHTS,
                rect=_field_input(FIELD_INPUT),
                output=FIELD_OUTPUT,
            )
        elif MODEL_CHAIN == "intel":
            _classifier = YoloClassifier(MODEL_WEIGHTS, MODEL_IMGSZ, MODEL_DEVICE)
        else:
            raise ValueError(f"MODEL_CHAIN 은 intel 또는 field 다: {MODEL_CHAIN!r}")
    return _classifier


def _stub_by_category(
    category: str | None, seed_key: str, per_code: Mapping[str, float] | None = None
) -> ChannelResult:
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
    j = decide(
        ImageScores(labels=labels, anomaly=max(labels.values())),
        DISPLAY_THRESHOLD,
        DISPLAY_THRESHOLDS if per_code is None else per_code,
    )
    return ChannelResult(
        status=j.status,
        image_score=j.image_score,
        threshold=j.threshold,
        is_stub=True,
        defects=list(j.defects),
        note="MODEL_STUB=category — 정답 라벨에서 지어낸 확률. 모델 결과 아님",
    )


def classify_image(
    image_path: Path | None,
    category_hint: str | None = None,
    per_code: Mapping[str, float] | None = None,
) -> ChannelResult:
    """사진 1장으로 이미지 채널을 판정한다. `None` 이면 사진이 없는 것 → HOLD.

    `category_hint` 는 더미 방식 "category" 에서만 쓴다. 실제 모델은 보지 않는다.
    `per_code` 는 공정별 결함 임계값(services/defect_thresholds.py, 11-27) — 주지 않으면 서버 설정 `DISPLAY_THRESHOLDS`.
    """
    model = _get_classifier()
    if model is None and MODEL_STUB == "category" and image_path is not None:
        return _stub_by_category(category_hint, str(image_path), per_code)
    if model is None:
        return ChannelResult(
            status="HOLD",
            image_score=None,
            threshold=None,
            is_stub=True,
            note="ML 모델 미연결 — MODEL_WEIGHTS 가 없다. 가중치(last.pt) 경로를 설정하면 실제 판정.",
        )
    if image_path is None:
        j = decide(None, DISPLAY_THRESHOLD)
        return ChannelResult(
            status=j.status,
            image_score=None,
            threshold=j.threshold,
            is_stub=False,
            note="이미지 없음 — image_missing 처리 대상",
        )
    row = model.predict([image_path])[0]
    if row is None:
        j = decide(None, DISPLAY_THRESHOLD)
        return ChannelResult(
            status=j.status,
            image_score=None,
            threshold=j.threshold,
            is_stub=False,
            note="바운딩 박스 무검출 — 비드 박스를 못 찾아 판단 보류. 사람이 박스를 그려야 한다",
        )
    j = decide(
        scores_from_softmax(model.names, row, multilabel=FIELD_OUTPUT == "sigmoid"),
        DISPLAY_THRESHOLD,
        DISPLAY_THRESHOLDS if per_code is None else per_code,
    )
    return ChannelResult(
        status=j.status,
        image_score=j.image_score,
        threshold=j.threshold,
        is_stub=False,
        defects=list(j.defects),
    )
