"""관리자 호출(FR-27) 요청·응답 모양."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, ConfigDict, computed_field


class CallCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    process_id: int
    inspection_id: int | None = None


class CallOut(BaseModel):
    call_id: int
    requested_by: int | None
    inspection_id: int | None
    process_id: int
    requested_at: dt.datetime
    seen_at: dt.datetime | None
    completed_by: int | None = None
    completed_at: dt.datetime | None = None
    bead_no: int | None = None
    defect_code: str | None = None

    model_config = {"from_attributes": True}

    @computed_field
    @property
    def reason(self) -> str | None:
        """자동 호출 사유는 서버가 결정한다."""
        return (
            "동일 결함 5건 발생" if self.requested_by is None and self.bead_no is not None else None
        )
