"""FastAPI 앱. 실행: `uvicorn app.main:app --reload` (backend/ 에서).

API 스펙은 이 앱이 만드는 /docs (OpenAPI) 가 기준이다. 별도 계약 문서를 두지 않는다.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.api import auth


def create_app() -> FastAPI:
    app = FastAPI(title="Weld Defect — 백엔드", version="0.1.0")
    app.include_router(auth.router)
    return app


app = create_app()
