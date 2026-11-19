"""ApiGate — /api 요청을 한 번에 limit 건까지만 들여보낸다 (11-12, DB 연결 풀 고갈로 사이트가 멈춘 일)."""

from __future__ import annotations

import asyncio

import httpx

from app.db.session import POOL_MAX
from app.main import API_CONCURRENCY, ApiGate


def _run(paths: list[str], limit: int) -> int:
    """paths 를 동시에 보내고, 안쪽 앱에 한꺼번에 들어가 있던 요청의 최대 수를 돌려준다."""
    inside = peak = 0

    async def inner(scope, receive, send):
        nonlocal inside, peak
        inside += 1
        peak = max(peak, inside)
        await asyncio.sleep(0.02)
        inside -= 1
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    async def go():
        transport = httpx.ASGITransport(app=ApiGate(inner, limit=limit))
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            answers = await asyncio.gather(*(c.get(p) for p in paths))
        assert all(a.status_code == 200 for a in answers)  # 줄을 설 뿐 거절하지 않는다

    asyncio.run(go())
    return peak


def test_api_requests_wait_in_line():
    assert _run(["/api/inspections/1"] * 20, limit=3) == 3


def test_screen_files_are_not_held_back():
    assert _run(["/assets/index.js"] * 20, limit=3) == 20


def test_gate_is_smaller_than_the_connection_pool():
    assert API_CONCURRENCY < POOL_MAX
