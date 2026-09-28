"""샘플 조회(FR-01) 응답 모양."""

from __future__ import annotations

from pydantic import BaseModel


class SampleOut(BaseModel):
    sample_id: str
    batch_id: str
    category: str | None
    image_paths: list[str] | None
    # 화면이 <img src> 에 그대로 넣는 주소. 순서가 촬영 각도 순번 (0~4)
    image_urls: list[str] = []
    audio_path: str | None
    sensor_path: str | None
