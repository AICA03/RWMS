"""판정 생성·조회(FR-02·03·14)·심각도(FR-04)·조치기록(FR-06) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class DefectProbabilityOut(BaseModel):
    defect_code: str
    name: str
    probability: float
    is_over_threshold: bool


class InspectionCreate(BaseModel):
    sample_id: str
    process_id: int


class ActionOut(BaseModel):
    action_id: int
    inspection_id: int
    content: str
    result_status: str | None
    performed_by: int
    performed_at: dt.datetime

    model_config = {"from_attributes": True}


class InspectionOut(BaseModel):
    inspection_id: int
    sample_id: str
    process_id: int
    status: str
    threshold: float | None
    is_conflict: bool
    inspected_at: dt.datetime
    image_score: float | None
    image_missing: bool
    audio_score: float | None
    audio_missing: bool
    sensor_score: float | None
    sensor_missing: bool
    severity_grade: str | None
    severity_note: str | None
    defects: list[DefectProbabilityOut] = []
    # 근거 사진 주소 (FR-04). 화면이 <img src> 에 그대로 넣는다. 순서가 촬영 각도 순번
    image_urls: list[str] = []
    # ml_bridge가 더미(HOLD)로 응답했을 때만 채워짐 — DB 컬럼이 아니라 그 이유를
    # 화면에 바로 보여주기 위한 응답 전용 필드.
    stub_note: str | None = None
    # 조치·재검사 기록 (FR-06). 오래된 순
    actions: list[ActionOut] = []


class SeverityUpdate(BaseModel):
    severity_grade: str = Field(pattern="^(USE_AS_IS|REPAIR|REJECT)$")
    severity_note: str | None = None


class ActionCreate(BaseModel):
    content: str
    param_before: dict | None = None
    param_after: dict | None = None
    result_status: str | None = Field(
        default=None, pattern="^(NORMAL|PARTIAL_IMPROVED|SAME|OTHER_DEFECT)$"
    )
