"""샘플 조회(FR-01) 응답 모양."""

from __future__ import annotations

from pydantic import BaseModel


class SampleOut(BaseModel):
    sample_id: str
    batch_id: str
    category: str | None
    image_paths: list[str] | None
    audio_path: str | None
    sensor_path: str | None

    model_config = {"from_attributes": True}
