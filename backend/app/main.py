"""FastAPI 앱. 실행: `uvicorn app.main:app --reload` (backend/ 에서).

API 스펙은 이 앱이 만드는 /docs (OpenAPI) 가 기준이다. 별도 계약 문서를 두지 않는다.
"""

from __future__ import annotations

import asyncio
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DataError

from app import config
from app.api import (
    auth,
    calls,
    inspections,
    knowhow,
    notices,
    reports,
    samples,
    settings,
    shifts,
    stats,
    stream,
    stt,
    tasks,
    users,
)
from app.api import (
    drive_inbox as drive_inbox_api,
)
from app.db.access import AccessDenied
from app.db.session import POOL_MAX
from app.services import drive_inbox, embeddings

NO_CACHE = {"Cache-Control": "no-cache"}
IMMUTABLE = "public, max-age=31536000, immutable"
# 동시에 처리하는 /api 요청 수. 풀(POOL_MAX)보다 10 적게 — 스트림·Drive 수신함 스레드도 같은 풀을 쓴다
API_CONCURRENCY = POOL_MAX - 10


class ApiGate:
    """/api 요청을 한 번에 limit 건까지만 들여보내고 나머지는 줄을 세운다 (11-12).

    들어온 요청이 DB 연결 풀보다 많으면 스레드와 연결이 서로를 기다리며 멈춘다(db/session.py 주석).
    여기서 기다리는 요청은 스레드도 연결도 쥐지 않으므로 몰려도 늦어질 뿐 멈추지 않는다.
    화면 파일(/assets 등)은 DB 를 쓰지 않아 그냥 지나간다.
    """

    def __init__(self, app, limit: int) -> None:
        self.app = app
        self.slots = asyncio.Semaphore(limit)

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return
        async with self.slots:
            await self.app(scope, receive, send)


class _ImmutableFiles(StaticFiles):
    """해시 이름 번들(/assets/*)용 — 응답마다 1년 불변 캐시 헤더를 붙인다."""

    async def get_response(self, path: str, scope):  # type: ignore[override]
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = IMMUTABLE
        return response


def create_app() -> FastAPI:
    docs = {} if config.API_DOCS else {"docs_url": None, "redoc_url": None, "openapi_url": None}
    app = FastAPI(title="Weld Defect — 백엔드", version="0.1.0", **docs)
    app.add_middleware(ApiGate, limit=API_CONCURRENCY)
    if config.EMBED_WARMUP:
        threading.Thread(
            target=embeddings.embed_query, args=("warmup",), name="embed-warmup", daemon=True
        ).start()
    app.include_router(auth.router)
    app.include_router(samples.router)
    app.include_router(inspections.router)
    app.include_router(tasks.router)
    app.include_router(calls.router)
    app.include_router(stream.router)
    app.include_router(stats.router)
    app.include_router(users.router)
    app.include_router(settings.router)
    app.include_router(shifts.router)
    app.include_router(knowhow.router)
    app.include_router(reports.router)
    app.include_router(stt.router)
    app.include_router(notices.router)
    app.include_router(drive_inbox_api.router)
    # Drive 수신함 — 설정이 다 갖춰진 서버에서만 돈다 (11-11). 테스트·개발 PC 에서는 아무것도 안 한다
    drive_inbox.runner.start_if_enabled()

    # 시연용 단일 파일 UI (frontend/prototype). 같은 오리진이라 세션 쿠키가 그대로 먹는다.
    frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
    ui_dir = frontend_dir / "prototype"
    if ui_dir.is_dir():
        app.mount("/ui", StaticFiles(directory=str(ui_dir), html=True), name="ui")

    @app.exception_handler(AccessDenied)
    def handle_access_denied(request: Request, exc: AccessDenied) -> JSONResponse:
        """담당 공정 밖 쓰기 시도(access.require_process) — FR-22·NFR-13."""
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    # DB·날짜가 담을 수 없는 값 — 입력 검사는 지나고 DB·날짜 계산에서 터져 500 이었다 (11-20 백엔드 점검 L1·L2).
    # bigint 를 넘는 숫자 · NUL 문자가 든 글 · 칸보다 긴 글은 DataError, 달력 끝 날짜에 하루를 더하고 빼면
    # OverflowError 다. 경로마다 막지 않고 여기서 422 로 답한다 (세션은 get_db 가 닫으며 되돌린다)
    @app.exception_handler(DataError)
    @app.exception_handler(OverflowError)
    def handle_value_out_of_range(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=422, content={"detail": "저장하거나 계산할 수 없는 값이 들어 있습니다"}
        )

    # React 빌드 결과 (frontend/dist, `npm run build`) 를 같은 오리진에서 서빙한다 (10-13).
    # 배포·시연 때 포트 하나(8000)로 화면과 API 를 함께 낸다 — Vite 개발 프록시 없이도 쿠키가 먹는다.
    # dist 가 없으면(개발 중) 아무것도 걸지 않는다. /api 는 위 라우터가 먼저 받는다.
    # 캐시(11-05 소민 요청 A4): /assets/* 는 파일명에 해시가 붙어 내용이 바뀌면 이름도 바뀌므로 1년 불변,
    # index.html 과 그 밖의 루트 파일은 이름이 고정이라 매번 서버에 물어본다 — 배포 뒤 Ctrl+F5 없이 새 번들
    dist_dir = frontend_dir / "dist"
    if (dist_dir / "index.html").is_file():
        app.mount("/assets", _ImmutableFiles(directory=str(dist_dir / "assets")), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str) -> FileResponse:
            """파일이 있으면 그 파일, 없으면 index.html — 화면 경로(/result 등)는 React Router 가 처리."""
            if full_path.startswith("api/"):
                raise HTTPException(status.HTTP_404_NOT_FOUND)
            target = (dist_dir / full_path).resolve()
            if full_path and target.is_file() and dist_dir in target.parents:
                return FileResponse(str(target), headers=NO_CACHE)
            return FileResponse(str(dist_dir / "index.html"), headers=NO_CACHE)

    return app


app = create_app()
