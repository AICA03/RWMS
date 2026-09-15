"""학습·평가에 똑같이 쓰는 이미지 변환. 크기 조정 방식은 config의 data.resize_mode로 정한다."""

from __future__ import annotations

import torchvision.transforms as T
from PIL import Image

PAD_FILL = (114, 114, 114)  # ultralytics letterbox와 같은 회색


class Letterbox:
    """긴 변을 size에 맞추고 남는 곳을 회색으로 채운다 — 종횡비를 지킨다."""

    def __init__(self, size: int):
        self.size = size

    def __call__(self, im: Image.Image) -> Image.Image:
        w, h = im.size
        scale = self.size / max(w, h)
        resized = im.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.BILINEAR)
        canvas = Image.new("RGB", (self.size, self.size), PAD_FILL)
        canvas.paste(resized, ((self.size - resized.width) // 2, (self.size - resized.height) // 2))
        return canvas


def build_transform(resize_mode: str, imgsz: int):
    """분류 모델 입력(0~1 RGB 텐서)을 만든다.

    ultralytics 기본 변환은 짧은 변 기준 중앙 크롭이라 2.22:1 원본의 양옆 절반 이상이 잘린다.
    결함이 화면 전 영역에 있으므로(데이터 분석) 크롭 없이 늘리기(stretch)나 패딩(pad)만 허용한다.
    """
    if resize_mode == "stretch":
        resize = T.Resize((imgsz, imgsz))
    elif resize_mode == "pad":
        resize = Letterbox(imgsz)
    else:
        raise ValueError(f"data.resize_mode는 stretch 또는 pad여야 한다: {resize_mode!r}")
    return T.Compose([resize, T.ToTensor()])
