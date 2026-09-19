"""학습·평가에 똑같이 쓰는 이미지 변환. 크기 조정 방식은 config의 data.resize_mode로 정한다."""

from __future__ import annotations

import torchvision.transforms as T
from PIL import Image

PAD_FILL = (114, 114, 114)  # ultralytics letterbox와 같은 회색


def size_pair(imgsz: int | list[int]) -> tuple[int, int]:
    """config의 data.imgsz를 (높이, 너비)로 만든다. 정수 하나면 정사각이다."""
    if isinstance(imgsz, int):
        return imgsz, imgsz
    h, w = imgsz
    return int(h), int(w)


class Letterbox:
    """캔버스 안에 종횡비를 지켜 넣고 남는 곳을 회색으로 채운다."""

    def __init__(self, height: int, width: int):
        self.height, self.width = height, width

    def __call__(self, im: Image.Image) -> Image.Image:
        w, h = im.size
        scale = min(self.width / w, self.height / h)
        resized = im.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.BILINEAR)
        canvas = Image.new("RGB", (self.width, self.height), PAD_FILL)
        canvas.paste(resized, ((self.width - resized.width) // 2, (self.height - resized.height) // 2))
        return canvas


def build_transform(resize_mode: str, imgsz: int | list[int]):
    """분류 모델 입력(0~1 RGB 텐서)을 만든다.

    ultralytics 기본 변환은 짧은 변 기준 중앙 크롭이라 2.22:1 원본의 양옆 절반 이상이 잘린다.
    결함이 화면 전 영역에 있으므로(데이터 분석) 크롭 없이 늘리기(stretch)나 패딩(pad)만 허용한다.

    native는 원본 비율에 맞춘 비정사각 캔버스로 늘린다 — 왜곡도 여백도 없다(4단계 비교 축).
    연산은 stretch와 같고, 보고서에서 두 조건을 구분하려고 이름을 나눠 둔다.
    """
    height, width = size_pair(imgsz)
    if resize_mode == "native" and height == width:
        raise ValueError("native는 비정사각 imgsz([h, w])여야 한다. 정사각이면 stretch다")
    if resize_mode in ("stretch", "native"):
        resize = T.Resize((height, width))
    elif resize_mode == "pad":
        resize = Letterbox(height, width)
    else:
        raise ValueError(f"data.resize_mode는 stretch, native, pad 중 하나여야 한다: {resize_mode!r}")
    return T.Compose([resize, T.ToTensor()])
