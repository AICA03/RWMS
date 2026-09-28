"""FastAPI 앱. 실행: `uvicorn app.main:app --reload` (backend/ 에서).

API 스펙은 이 앱이 만드는 /docs (OpenAPI) 가 기준이다. 별도 계약 문서를 두지 않는다.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import (
    auth,
    calls,
    inspections,
    knowhow,
    reports,
    samples,
    stats,
    stream,
    tasks,
    users,
)
from app.db.access import AccessDenied


def create_app() -> FastAPI:
    app = FastAPI(title="Weld Defect — 백엔드", version="0.1.0")
    app.include_router(auth.router)
    app.include_router(samples.router)
    app.include_router(inspections.router)
    app.include_router(tasks.router)
    app.include_router(calls.router)
    app.include_router(stream.router)
    app.include_router(stats.router)
    app.include_router(users.router)
    app.include_router(knowhow.router)
    app.include_router(reports.router)

    @app.exception_handler(AccessDenied)
    def handle_access_denied(request: Request, exc: AccessDenied) -> JSONResponse:
        """담당 공정 밖 쓰기 시도(access.require_process) — FR-22·NFR-13."""
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    return app


app = create_app()
