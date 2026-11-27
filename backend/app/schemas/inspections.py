"""판정 생성·조회(FR-02·03·14)·심각도(FR-04)·조치기록(FR-06) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class DefectProbabilityOut(BaseModel):
    defect_code: str
    name: str
    probability: float
    is_over_threshold: bool
    # 이 결함에 적용한 공정별 기준 (11-27, 프론트 요청). 화면의 확률은 반올림될 수 있으니 판정은 is_over_threshold 를 따른다
    threshold: float | None = None


class BeadOut(BaseModel):
    """세트 판정의 비드 1개 (API_REQUESTS.md 11절, 10-28). `image_url` 은 그 비드 사진."""

    bead_no: int
    image_url: str | None
    status: str
    image_score: float | None
    defects: list[DefectProbabilityOut] = []


class InspectionCreate(BaseModel):
    sample_id: str
    # 11-10 (소민 14절 R2): 현장 샘플(`field/<part_no>`)은 서버가 부품 side 로 공정(RH·LH)을 정하므로
    # 생략 가능하고 주어도 무시한다. side 가 없는 Intel 샘플만 이 값을 쓴다 (없으면 422)
    process_id: int | None = None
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
    # 공정 code = 부품 좌우 "RH" | "LH" (11-10, R3). 공정 표의 code 와 같다
    side: str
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


class SimilarKnowhowOut(BaseModel):
    """유사 현장 지식 1건 (FR-09, 11-03). 제목·본문·주의사항은 보는 사람 언어 번역이 있으면 그것."""

    knowhow_id: int
    title: str | None
    content: str
    caution: str | None
    defect_codes: list[str]
    author_name: str
    created_at: dt.datetime
    # 코사인 유사도 0~1 (가까울수록 1). 임베딩 모델이 없으면 null — 결함 코드 필터만 적용된 결과
    similarity: float | None


class SimilarActionOut(BaseModel):
    """같은 결함을 겪은 다른 판정의 조치 기록 1건."""

    action_id: int
    inspection_id: int
    content: str  # 보는 사람 언어
    content_language: str | None
    result_status: str | None
    effective: bool  # 재검사 결과가 정상·부분 개선
    performed_by: int
    performed_at: dt.datetime
    defect_codes: list[str]  # 그 판정의 기준 초과 결함


class SimilarOut(BaseModel):
    """GET /api/inspections/{id}/similar — 상세 보기 「유사 사례 Top 3」·「추천 조치 후보」."""

    inspection_id: int
    defect_codes: list[str]  # 이 판정의 기준 초과 결함 (검색 기준)
    defect_names: list[str]
    knowhow: list[SimilarKnowhowOut] = []
    actions: list[SimilarActionOut] = []
    # 가장 가까운 현장 지식의 실제 조치, 없으면 효과 있었던 최근 조치. LLM 이 아니라 검색 결과 그대로
    recommendation: str | None = None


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
