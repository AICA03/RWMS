"""통계(S-01 · FR-10) 응답 모양. 기본은 오늘, 기간을 고를 수 있다."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel


class DefectCount(BaseModel):
    defect_code: str
    name: str
    count: int  # 임계값을 넘은 판정 수


class DailyCount(BaseModel):
    date: dt.date
    normal: int
    defect: int
    hold: int


class ProcessCount(BaseModel):
    """공정별 상태 집계 (10-21 · API_REQUESTS.md 4절) — 화면의 공정(RH·LH)별 불량률 재료."""

    process_id: int
    code: str  # "RH" | "LH" (11-10, 14절 R6)
    normal: int
    defect: int
    hold: int


class BeadCount(BaseModel):
    """공정 × 비드 순번(1~5)별 모델 판정 집계 (11-10, 14절 R6) — 관리자 통계 「공정별 비드 품질」 재료.
    세트 판정(`inspection.beads`)만 센다. 비드에는 조치가 안 달리므로 basis 와 무관하게 모델 판정이다."""

    process_id: int
    bead_no: int
    normal: int
    defect: int
    hold: int


class StatsOut(BaseModel):
    date_from: dt.date
    date_to: dt.date  # 포함
    total: int
    normal: int
    defect: int
    hold: int
    # 확인 필요 작업 — 기간 안 판정에 붙은 TASK 중 아직 NEW 인 것
    pending_tasks: int
    defects: list[DefectCount]
    daily: list[DailyCount]
    by_process: list[ProcessCount]
    by_bead: list[BeadCount] = []
