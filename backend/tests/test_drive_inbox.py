"""Drive 수신함 (11-11, services/drive_inbox.py) — 휴대폰 사진 2장 = 부품 1개(비드 3 + 2)로 묶어 판정한다.

Drive 와 바운딩 박스 모델은 대역이다. 사진의 **가로 픽셀 수**가 비드 수를 정한다(300 → 3개, 200 → 2개 …) —
`ml_bridge.bead_boxes` 를 그 규칙으로 바꿔 끼운다. DB 는 실제 것을 쓰고 만든 행은 끝나면 지운다.
"""

from __future__ import annotations

import datetime as dt
import io

import httpx
import pytest
from conftest import login_as
from PIL import Image
from sqlalchemy import delete, select

from app import config
from app.db.models import (
    DriveInboxFile,
    Inspection,
    InspectionDefect,
    Task,
    WeldSample,
)
from app.db.session import SessionLocal, create_all
from app.services import drive_inbox, ml_bridge, part_side

T0 = dt.datetime(2026, 11, 11, 4, 5, 0, tzinfo=dt.timezone.utc)  # 현장 시각 13:05:00
LATER = T0 + dt.timedelta(minutes=5)  # 보류를 확정할 만큼 지난 시각
SOON = T0 + dt.timedelta(seconds=20)  # 갓 찍은 사진 — 아직 확정하지 않는다


def _jpeg(beads: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (beads * 100, 90), (120, 120, 120)).save(buf, "JPEG")
    return buf.getvalue()


class FakeDrive:
    """폴더 → 파일 목록. `add` 로 사진을 올린다."""

    def __init__(self) -> None:
        self.folders = {"RH": "f-rh", "LH": "f-lh"}
        self.files: dict[str, list[drive_inbox.DriveFile]] = {"f-rh": [], "f-lh": []}
        self.data: dict[str, bytes] = {}
        self.downloads = 0

    def add(self, side: str, name: str, beads: int, sec: int) -> str:
        fid = f"t-drive-{name}"
        self.files[self.folders[side]].append(
            drive_inbox.DriveFile(fid, f"{name}.jpg", T0 + dt.timedelta(seconds=sec))
        )
        self.data[fid] = _jpeg(beads)
        return fid

    def subfolders(self, folder_id):
        return dict(self.folders)

    def images(self, folder_id):
        return list(self.files[folder_id])

    def download(self, file_id):
        self.downloads += 1
        return self.data[file_id]


@pytest.fixture()
def inbox(tmp_path, monkeypatch):
    create_all()  # drive_inbox_file 표 (새 표라 create_all 이 만든다)
    monkeypatch.setattr(config, "FIELD_DATA_ROOT", str(tmp_path))
    monkeypatch.setattr(drive_inbox, "FOLDER_ID", "root")

    def fake_boxes(im, conf):
        n = im.size[0] // 100
        return [[k / n + 0.02, 0.1, (k + 1) / n - 0.02, 0.9] for k in range(n)]

    monkeypatch.setattr(ml_bridge, "bead_boxes", fake_boxes)
    drive = FakeDrive()
    yield drive, tmp_path
    with SessionLocal() as s:
        rows = list(
            s.scalars(select(DriveInboxFile).where(DriveInboxFile.file_id.like("t-drive-%")))
        )
        samples = {r.sample_id for r in rows if r.sample_id}
        iids = list(
            s.scalars(select(Inspection.inspection_id).where(Inspection.sample_id.in_(samples)))
        )
        s.execute(delete(Task).where(Task.inspection_id.in_(iids)))
        s.execute(delete(InspectionDefect).where(InspectionDefect.inspection_id.in_(iids)))
        s.execute(delete(Inspection).where(Inspection.inspection_id.in_(iids)))
        s.execute(delete(WeldSample).where(WeldSample.sample_id.in_(samples)))
        s.execute(delete(DriveInboxFile).where(DriveInboxFile.file_id.like("t-drive-%")))
        s.commit()


def _rows() -> dict[str, DriveInboxFile]:
    with SessionLocal() as s:
        rows = s.scalars(select(DriveInboxFile).where(DriveInboxFile.file_id.like("t-drive-%")))
        return {r.file_id: r for r in rows}


def _poll(drive, now=LATER, cache=None):
    with SessionLocal() as s:
        return drive_inbox.poll_once(s, drive, cache, now)


def test_two_photos_become_one_part_with_five_beads(inbox):
    drive, root = inbox
    a1 = drive.add("LH", "a1", 3, 0)
    a2 = drive.add("LH", "a2", 2, 15)

    r = _poll(drive)

    assert (r.judged, r.held, r.waiting, r.errors) == (1, 0, 0, 0)
    rows = _rows()
    assert rows[a1].status == rows[a2].status == "DONE"
    sample_id = rows[a1].sample_id
    assert sample_id == rows[a2].sample_id == "field/up-lh-20261111-130500"
    assert part_side.side_of(sample_id) == "LH"
    with SessionLocal() as s:
        sample = s.get(WeldSample, sample_id)
        insp = s.get(Inspection, rows[a1].inspection_id)
        lh = {code: pid for pid, code in part_side.process_codes(s).items()}["LH"]
        assert sample.split == "UPLOAD" and len(sample.image_paths) == 5
        assert insp.process_id == lh, "올린 폴더가 공정을 정한다"
        assert [b["bead_no"] for b in insp.beads] == [1, 2, 3, 4, 5]
    folder = root / "uploads" / "up-lh-20261111-130500"
    assert sorted(p.name for p in folder.iterdir()) == [
        "bead_1.jpg",
        "bead_2.jpg",
        "bead_3.jpg",
        "bead_4.jpg",
        "bead_5.jpg",
        "src_1.jpg",
        "src_2.jpg",
    ]
    with Image.open(folder / "bead_1.jpg") as im:
        assert im.size[0] < 300, "비드 하나만 잘라 낸 사진이다"

    again = _poll(drive)
    assert (again.judged, again.held) == (0, 0), "처리한 파일은 다시 보지 않는다"


def test_a_missing_photo_holds_only_that_part_and_the_rest_still_pair(inbox):
    """A 의 둘째 장이 빠졌다 — A 의 첫 장만 보류하고 B 는 제대로 묶인다(다른 부품끼리 묶이지 않는다)."""
    drive, _ = inbox
    a1 = drive.add("RH", "a1", 3, 0)
    b1 = drive.add("RH", "b1", 3, 30)
    b2 = drive.add("RH", "b2", 2, 45)

    r = _poll(drive)

    rows = _rows()
    assert (r.judged, r.held) == (1, 1)
    assert rows[a1].status == "HOLD" and "2개여야" in rows[a1].note
    assert rows[b1].status == rows[b2].status == "DONE"
    assert rows[b1].sample_id == rows[b2].sample_id


def test_wrong_first_photo_is_held(inbox):
    drive, _ = inbox
    two = drive.add("RH", "two", 2, 0)
    one = drive.add("RH", "one", 1, 10)

    r = _poll(drive)

    rows = _rows()
    assert (r.judged, r.held) == (0, 2)
    assert "비드 2개 사진" in rows[two].note and "비드 1개 사진" in rows[one].note
    assert rows[two].inspection_id is None


def test_fresh_photos_wait_for_a_late_upload_before_being_held(inbox):
    """업로드는 찍은 순서대로 도착하지 않는다 — 갓 찍은 사진은 보류를 미루고 늦게 온 짝과 묶는다."""
    drive, _ = inbox
    cache: dict = {}
    a1 = drive.add("RH", "a1", 3, 0)
    b1 = drive.add("RH", "b1", 3, 12)  # A 의 둘째 장(6초)이 아직 안 올라왔다

    r = _poll(drive, now=SOON, cache=cache)
    assert (r.judged, r.held, r.waiting) == (0, 0, 1) and _rows() == {}

    a2 = drive.add("RH", "a2", 2, 6)  # 늦게 도착
    b2 = drive.add("RH", "b2", 2, 18)
    downloads = drive.downloads
    r = _poll(drive, now=SOON, cache=cache)

    rows = _rows()
    assert (r.judged, r.held) == (2, 0)
    assert rows[a1].sample_id == rows[a2].sample_id != rows[b1].sample_id == rows[b2].sample_id
    assert drive.downloads == downloads + 2, "기다리던 사진은 다시 내려받지 않는다"


def test_lone_first_photo_waits_then_is_held(inbox):
    drive, _ = inbox
    a1 = drive.add("LH", "a1", 3, 0)

    assert _poll(drive, now=T0 + dt.timedelta(minutes=3)).waiting == 1
    assert _rows() == {}

    r = _poll(drive, now=T0 + dt.timedelta(minutes=11))
    assert r.held == 1 and "올라오지 않았습니다" in _rows()[a1].note


def test_broken_file_is_recorded_and_skipped(inbox):
    drive, _ = inbox
    bad = drive.add("RH", "bad", 3, 0)
    drive.data[bad] = b"not an image"
    a1 = drive.add("RH", "a1", 3, 10)
    a2 = drive.add("RH", "a2", 2, 20)

    r = _poll(drive)

    rows = _rows()
    assert (r.judged, r.errors) == (1, 1)
    assert rows[bad].status == "ERROR" and rows[a1].status == rows[a2].status == "DONE"


def test_box_helpers_order_along_the_bead_row_and_drop_duplicates():
    row = [[0.7, 0.1, 0.9, 0.9], [0.1, 0.1, 0.3, 0.9], [0.4, 0.1, 0.6, 0.9]]
    assert [b[0] for b in ml_bridge.order_boxes(row)] == [0.1, 0.4, 0.7]
    column = [[0.1, 0.6, 0.9, 0.8], [0.1, 0.1, 0.9, 0.3]]
    assert [b[1] for b in ml_bridge.order_boxes(column)] == [0.1, 0.6]
    boxes = [[0.1, 0.1, 0.3, 0.9], [0.11, 0.1, 0.31, 0.9], [0.5, 0.1, 0.7, 0.9]]
    kept = ml_bridge.distinct_boxes(boxes, [0.6, 0.9, 0.8])
    assert kept == [[0.11, 0.1, 0.31, 0.9], [0.5, 0.1, 0.7, 0.9]], "겹치면 신뢰도 높은 것만"


def test_upload_parts_carry_their_side_in_the_name():
    assert part_side.side_of("field/up-rh-20261111-130500") == "RH"
    assert part_side.side_of("field/up-lh-20261111-130500-2") == "LH"
    assert part_side.side_of("field/upgrade-part") is None


def test_google_drive_client_reads_folders_and_capture_time():
    def handler(request: httpx.Request) -> httpx.Response:
        q = request.url.params.get("q", "")
        assert request.headers["Authorization"] == "Bearer tok"
        if request.url.params.get("alt") == "media":
            return httpx.Response(200, content=b"bytes")
        if "folder" in q:
            return httpx.Response(200, json={"files": [{"id": "f1", "name": "RH"}]})
        return httpx.Response(
            200,
            json={
                "files": [
                    {
                        "id": "p1",
                        "name": "IMG_1.jpg",
                        "createdTime": "2026-11-11T05:00:00.000Z",
                        "imageMediaMetadata": {"time": "2026:11:11 13:05:23"},
                    },
                    {"id": "p2", "name": "IMG_2.jpg", "createdTime": "2026-11-11T05:00:01.000Z"},
                ]
            },
        )

    drive = drive_inbox.GoogleDrive("unused", httpx.Client(transport=httpx.MockTransport(handler)))
    drive._headers = lambda: {"Authorization": "Bearer tok"}

    assert drive.subfolders("root") == {"RH": "f1"}
    p1, p2 = drive.images("f1")
    assert p1.taken_at == dt.datetime(2026, 11, 11, 13, 5, 23, tzinfo=drive_inbox.KST)
    assert p2.taken_at == dt.datetime(2026, 11, 11, 5, 0, 1, tzinfo=dt.timezone.utc), (
        "EXIF 없으면 올린 시각"
    )
    assert drive.download("p1") == b"bytes"


def test_inbox_api_is_manager_only_and_reports_why_it_is_off(people, inbox):
    drive, _ = inbox
    drive.add("RH", "a1", 3, 0)
    drive.add("RH", "a2", 2, 10)
    _poll(drive)

    assert login_as(people, "worker").get("/api/drive-inbox").status_code == 403
    m = login_as(people, "manager")
    out = m.get("/api/drive-inbox").json()
    assert out["enabled"] is False and out["disabled_reason"], (
        "테스트 환경에는 서비스 계정 키가 없다"
    )
    assert out["beads_per_photo"] == [3, 2]
    assert out["counts"]["DONE"] >= 2
    assert {"t-drive-a1", "t-drive-a2"} <= {f["file_id"] for f in out["recent"]}
    assert m.post("/api/drive-inbox/poll").status_code == 409
