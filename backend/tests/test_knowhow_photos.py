"""현장 지식 사진 업로드 (FR-07 · 11-06, 소민 요청 A3).

`POST /api/knowhow/{id}/photos`(multipart) → `{photo_id, url}` · `GET` 파일 · `DELETE`.
jpg·png · 5MB · 5장. 파일은 KNOWHOW_MEDIA_ROOT 아래 — 테스트는 tmp_path 로 돌린다.
"""

from __future__ import annotations

import pytest
from conftest import login_as

from app import config
from app.api import knowhow as knowhow_api

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture(autouse=True)
def _media_root(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "KNOWHOW_MEDIA_ROOT", str(tmp_path))
    return tmp_path


def _knowhow(client) -> int:
    r = client.post(
        "/api/knowhow", json={"content": "기공 발생 시 노즐 청소", "defect_codes": ["C01"]}
    )
    assert r.status_code == 201, r.text
    return r.json()["knowhow_id"]


def _upload(client, kid: int, data: bytes = JPEG, name: str = "a.jpg"):
    return client.post(f"/api/knowhow/{kid}/photos", files={"file": (name, data, "image/jpeg")})


def test_upload_list_fetch_and_delete(people, _media_root):
    w = login_as(people, "worker")
    kid = _knowhow(w)

    r = _upload(w, kid)
    assert r.status_code == 201, r.text
    photo = r.json()
    assert photo["url"] == f"/api/knowhow/{kid}/photos/{photo['photo_id']}"
    assert list(_media_root.glob(f"{kid}/*.jpg")), "파일이 루트/<knowhow_id>/ 아래에 놓인다"

    listed = next(k for k in w.get("/api/knowhow").json() if k["knowhow_id"] == kid)
    assert listed["photos"] == [photo]

    got = login_as(people, "other").get(photo["url"])
    assert got.status_code == 200 and got.content == JPEG
    assert got.headers["content-type"].startswith("image/jpeg")
    assert "immutable" in got.headers["cache-control"]

    assert w.delete(photo["url"]).status_code == 204
    assert w.get(photo["url"]).status_code == 404
    assert not list(_media_root.glob(f"{kid}/*")), "파일도 지운다"


def test_png_detected_by_bytes_not_header(people):
    w = login_as(people, "worker")
    kid = _knowhow(w)
    r = _upload(w, kid, PNG, "x.jpg")
    assert r.status_code == 201
    assert w.get(r.json()["url"]).headers["content-type"].startswith("image/png")


def test_rejects_other_types_and_oversize(people, monkeypatch):
    w = login_as(people, "worker")
    kid = _knowhow(w)
    assert _upload(w, kid, b"GIF89a" + b"\x00" * 10, "a.gif").status_code == 415
    monkeypatch.setattr(knowhow_api, "MAX_PHOTO_BYTES", 32)
    assert _upload(w, kid).status_code == 413


def test_limit_five_per_knowhow(people):
    w = login_as(people, "worker")
    kid = _knowhow(w)
    for _ in range(5):
        assert _upload(w, kid).status_code == 201
    assert _upload(w, kid).status_code == 409


def test_only_author_or_manager_uploads_and_deletes(people):
    w = login_as(people, "worker")
    kid = _knowhow(w)
    assert _upload(login_as(people, "other"), kid).status_code == 403
    r = _upload(login_as(people, "manager"), kid)
    assert r.status_code == 201
    assert login_as(people, "other").delete(r.json()["url"]).status_code == 403
    assert login_as(people, "manager").delete(r.json()["url"]).status_code == 204


def test_deleting_knowhow_removes_photos_and_files(people, _media_root):
    w = login_as(people, "worker")
    kid = _knowhow(w)
    url = _upload(w, kid).json()["url"]
    assert w.delete(f"/api/knowhow/{kid}").status_code == 204
    assert w.get(url).status_code == 404
    assert not list(_media_root.glob(f"{kid}/*"))
