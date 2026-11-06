"""정적 파일 캐시 헤더 (11-06, 소민 요청 A4). frontend/dist 가 없으면 건너뛴다.

index.html 은 매번 서버에 묻고(no-cache), 해시 이름 번들(/assets/*)은 1년 불변.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@pytest.fixture()
def dist_client():
    if not (DIST / "index.html").is_file():
        pytest.skip("frontend/dist 없음 — npm run build 뒤에 본다")
    return TestClient(create_app())


def test_index_and_spa_routes_are_no_cache(dist_client):
    for path in ("/", "/history", "/index.html"):
        r = dist_client.get(path)
        assert r.status_code == 200, path
        assert r.headers["cache-control"] == "no-cache", path


def test_hashed_assets_are_immutable(dist_client):
    bundle = next(iter((DIST / "assets").glob("*.js")), None)
    if bundle is None:
        pytest.skip("번들 없음")
    r = dist_client.get(f"/assets/{bundle.name}")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert dist_client.get("/assets/없는파일.js").status_code == 404
