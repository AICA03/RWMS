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
    """공정별 상태 집계 (10-21 · API_REQUESTS.md 4절) — 화면의 라인·공정별 불량률 재료."""

    process_id: int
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
