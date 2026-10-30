"""판정 생성·조회(FR-02·03·14)·심각도(FR-04)·조치기록(FR-06) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class DefectProbabilityOut(BaseModel):
    defect_code: str
    name: str
    probability: float
    is_over_threshold: bool


class BeadOut(BaseModel):
    """세트 판정의 비드 1개 (API_REQUESTS.md 11절, 10-28). `image_url` 은 그 비드 사진."""

    bead_no: int
    image_url: str | None
    status: str
    image_score: float | None
    defects: list[DefectProbabilityOut] = []


class InspectionCreate(BaseModel):
    sample_id: str
    process_id: int
    # 10-30 부터 판정 1건 = 샘플의 사진 전부(세트, API_REQUESTS.md 11절). 이 값은 받기만 하고 쓰지 않는다 —
    # 「시연 ▾」 가 n % 5 를 보내던 옛 빌드와의 호환용. 단일 사진 판정은 스트림(Intel)만 서비스 함수로 한다
    image_no: int | None = Field(default=None, ge=0, le=4)


class ActionOut(BaseModel):
    action_id: int
    inspection_id: int
    # 보는 사람 계정 언어로 번역한 조치 내용 (10-26). `[판정:…]` 같은 표시는 번역하지 않는다
    content: str
    # content 가 어떤 언어인가. 번역이 실패하면 "en"(저장된 영어). null 이면 다국어 도입 전 기록(원문 그대로)
    content_language: str | None = None
    # 작업자가 쓴(말한) 언어. null 이면 다국어 도입 전 기록
    source_language: str | None = None
    result_status: str | None
    performed_by: int
    performed_at: dt.datetime


class InspectionOut(BaseModel):
    inspection_id: int
    sample_id: str
    process_id: int
    status: str
    threshold: float | None
    is_conflict: bool
    inspected_at: dt.datetime
    image_no: int | None  # 단일 사진 판정이면 그 순번. 세트 판정(beads 있음)이나 사진 없음이면 NULL
    image_score: float | None
    image_missing: bool
    audio_score: float | None
    audio_missing: bool
    sensor_score: float | None
    sensor_missing: bool
    severity_grade: str | None
    severity_note: str | None
    defects: list[DefectProbabilityOut] = []
    # 근거 사진 주소 (FR-04). 세트 판정이면 비드 순서대로 전부, 단일 사진 판정이면 그 1장 (없으면 빈 목록)
    image_urls: list[str] = []
    # 세트 판정(10-28: 제품 1개 = 비드 5장)의 비드별 결과. 단일 사진 판정이면 빈 목록 — 화면은 1장으로 보여 준다
    beads: list[BeadOut] = []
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
