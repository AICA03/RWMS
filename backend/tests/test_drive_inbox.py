"""Drive 수신함 (11-11, services/drive_inbox.py) — 휴대폰 사진 5장 = 샘플 1개로 묶어 판정한다.

Drive 와 바운딩 박스 모델은 대역이다. `ml_bridge.bead_box` 는 사진 가운데 박스를 돌려주고, **가로 50px 사진**은
「비드를 못 찾은 사진」으로 친다. DB 는 실제 것을 쓰고 만든 행은 끝나면 지운다.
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
QUIET = T0 + dt.timedelta(minutes=3)  # 올리기가 끝나고 조용해진 뒤
LATE = T0 + dt.timedelta(minutes=30)  # 기다릴 만큼 기다린 뒤


def _jpeg(width: int = 400) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, 300), (120, 120, 120)).save(buf, "JPEG")
    return buf.getvalue()


class FakeDrive:
    """폴더 → 파일 목록. `add` 로 사진을 올린다. 올라온 시각은 촬영 10초 뒤로 둔다."""

    def __init__(self) -> None:
        self.folders = {"RH": "f-rh", "LH": "f-lh"}
        self.files: dict[str, list[drive_inbox.DriveFile]] = {"f-rh": [], "f-lh": [], "root": []}
        self.data: dict[str, bytes] = {}

    def add(self, side: str, name: str, sec: int, width: int = 400) -> str:
        fid = f"t-drive-{name}"
        taken = T0 + dt.timedelta(seconds=sec)
        folder = self.folders.get(side, "root")
        self.files[folder].append(
            drive_inbox.DriveFile(fid, f"{name}.jpg", taken, taken + dt.timedelta(seconds=10))
        )
        self.data[fid] = _jpeg(width)
        return fid

    def add_sample(self, side: str, tag: str, start: int) -> list[str]:
        return [self.add(side, f"{tag}{n}", start + 5 * n) for n in range(1, 6)]

    def subfolders(self, folder_id):
        return dict(self.folders)

    def images(self, folder_id):
        return list(self.files[folder_id])

    def download(self, file_id):
        return self.data[file_id]


@pytest.fixture()
def inbox(tmp_path, monkeypatch):
    create_all()  # drive_inbox_file 표 (새 표라 create_all 이 만든다)
    monkeypatch.setattr(config, "FIELD_DATA_ROOT", str(tmp_path))
    monkeypatch.setattr(drive_inbox, "FOLDER_ID", "root")
    monkeypatch.setattr(
        ml_bridge, "bead_box", lambda im: None if im.size[0] == 50 else [0.3, 0.2, 0.7, 0.8]
    )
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


def _poll(drive, now=QUIET):
    with SessionLocal() as s:
        return drive_inbox.poll_once(s, drive, now)


def test_five_photos_become_one_sample(inbox):
    drive, root = inbox
    ids = drive.add_sample("LH", "a", 0)

    r = _poll(drive)

    assert (r.judged, r.held, r.waiting, r.errors) == (1, 0, 0, 0)
    rows = _rows()
    assert {rows[i].status for i in ids} == {"DONE"}
    sample_id = rows[ids[0]].sample_id
    assert sample_id == "field/up-lh-20261111-130505", (
        "부품 번호 = 좌우 + 첫 사진 촬영 시각(현장 시각)"
    )
    assert {rows[i].sample_id for i in ids} == {sample_id}
    assert part_side.side_of(sample_id) == "LH"
    with SessionLocal() as s:
        sample = s.get(WeldSample, sample_id)
        insp = s.get(Inspection, rows[ids[0]].inspection_id)
        lh = {code: pid for pid, code in part_side.process_codes(s).items()}["LH"]
        assert sample.split == "UPLOAD" and len(sample.image_paths) == 5
        assert insp.process_id == lh, "올린 폴더가 공정을 정한다"
        assert [b["bead_no"] for b in insp.beads] == [1, 2, 3, 4, 5], "찍은 순서가 비드 순번"
    folder = root / "uploads" / "up-lh-20261111-130505"
    assert sorted(p.name for p in folder.iterdir()) == sorted(
        [f"bead_{n}.jpg" for n in range(1, 6)] + [f"src_{n}.jpg" for n in range(1, 6)]
    )
    with Image.open(folder / "bead_1.jpg") as crop, Image.open(folder / "src_1.jpg") as src:
        assert crop.size[0] < src.size[0], "비드만 잘라 낸 사진이다"

    again = _poll(drive)
    assert (again.judged, again.held) == (0, 0), "처리한 파일은 다시 보지 않는다"


def test_two_samples_are_split_by_capture_order_and_each_side_is_separate(inbox):
    drive, _ = inbox
    b = drive.add_sample("RH", "b", 60)  # 나중에 찍은 것을 먼저 올려도
    a = drive.add_sample("RH", "a", 0)
    lh = drive.add_sample("LH", "c", 30)

    r = _poll(drive)

    rows = _rows()
    assert r.judged == 3
    assert len({rows[i].sample_id for i in a}) == 1 and len({rows[i].sample_id for i in b}) == 1
    assert rows[a[0]].sample_id != rows[b[0]].sample_id
    assert part_side.side_of(rows[lh[0]].sample_id) == "LH"
    assert part_side.side_of(rows[a[0]].sample_id) == "RH"


def test_folder_must_be_quiet_before_grouping(inbox):
    """한창 올라오는 중에는 묶지 않는다 — 업로드는 찍은 순서대로 도착하지 않는다."""
    drive, _ = inbox
    drive.add_sample("RH", "a", 0)  # 마지막 파일이 T0+35초에 올라왔다

    r = _poll(drive, now=T0 + dt.timedelta(seconds=40))

    assert (r.judged, r.waiting) == (0, 5) and _rows() == {}
    assert _poll(drive, now=QUIET).judged == 1


def test_manual_poll_does_not_wait_for_quiet_and_reports_new_inspections(inbox):
    """화면에서 누른 것은 "다 올렸다"는 뜻 — 방금 올라온 사진도 바로 묶고, 만든 판정 ID 를 돌려준다 (11-12)."""
    drive, _ = inbox
    ids = drive.add_sample("RH", "a", 0)
    just_now = T0 + dt.timedelta(seconds=40)

    with SessionLocal() as s:
        r = drive_inbox.poll_once(s, drive, just_now, force=True)

    rows = _rows()
    assert r.judged == 1 and r.inspection_ids == [rows[ids[0]].inspection_id]


def test_poll_api_runs_now_and_returns_inspection_ids(people, inbox, monkeypatch):
    """「시연 ▾ → Drive 사진 가져와 판정」이 부르는 호출. 주기 러너 없이도(DRIVE_POLL_SEC=0) 된다."""
    drive, _ = inbox
    ids = drive.add_sample("LH", "a", 0)
    monkeypatch.setattr(drive_inbox, "disabled_reason", lambda: None)
    monkeypatch.setattr(drive_inbox, "POLL_SEC", 0)
    monkeypatch.setattr(drive_inbox.runner, "_drive", drive)
    drive_inbox.runner.start_if_enabled()
    assert drive_inbox.runner.status.running is False, "0 이면 주기 훑기를 띄우지 않는다"

    m = login_as(people, "manager")
    out = m.post("/api/drive-inbox/poll").json()

    rows = _rows()
    assert out["inspection_ids"] == [rows[ids[0]].inspection_id] and out["held"] == 0
    detail = m.get(f"/api/inspections/{out['inspection_ids'][0]}").json()
    assert detail["side"] == "LH" and len(detail["image_urls"]) == 5
    assert m.post("/api/drive-inbox/poll").json()["inspection_ids"] == [], (
        "새 사진이 없으면 빈 목록"
    )
    assert login_as(people, "worker").post("/api/drive-inbox/poll").status_code == 403


def test_incomplete_sample_waits_then_is_held(inbox):
    drive, _ = inbox
    ids = [drive.add("RH", f"a{n}", 5 * n) for n in range(1, 4)]  # 3장만

    r = _poll(drive)
    assert (r.judged, r.held, r.waiting) == (0, 0, 3) and _rows() == {}

    r = _poll(drive, now=LATE)
    rows = _rows()
    assert r.held == 3 and all("채워지지 않았습니다" in rows[i].note for i in ids)
    assert rows[ids[0]].inspection_id is None


def test_photos_taken_far_apart_are_not_one_sample(inbox):
    """오전에 한 장만 찍힌 사진이 오후 샘플과 묶이지 않는다 — 그 한 장만 보류하고 다시 묶는다."""
    drive, _ = inbox
    stray = drive.add("RH", "stray", -3600)
    ids = drive.add_sample("RH", "a", 0)

    r = _poll(drive)

    rows = _rows()
    assert (r.judged, r.held) == (1, 1)
    assert rows[stray].status == "HOLD" and "촬영 간격" in rows[stray].note
    assert {rows[i].status for i in ids} == {"DONE"}


def test_sample_with_a_photo_without_bead_is_held_whole(inbox):
    drive, _ = inbox
    ids = [drive.add("RH", f"a{n}", 5 * n, width=50 if n == 3 else 400) for n in range(1, 6)]

    r = _poll(drive)

    rows = _rows()
    assert (r.judged, r.held) == (0, 5)
    assert all(rows[i].status == "HOLD" and "3번째 사진" in rows[i].note for i in ids)
    with SessionLocal() as s:
        assert (
            s.scalar(select(WeldSample).where(WeldSample.sample_id.like("field/up-rh-%"))) is None
        )


def test_broken_file_is_recorded_and_the_next_sample_still_runs(inbox):
    drive, _ = inbox
    bad = drive.add_sample("RH", "bad", 0)
    drive.data[bad[1]] = b"not an image"
    good = drive.add_sample("RH", "good", 60)

    r = _poll(drive)

    rows = _rows()
    assert (r.judged, r.errors) == (1, 5)
    assert {rows[i].status for i in bad} == {"ERROR"} and {rows[i].status for i in good} == {"DONE"}


def test_photos_outside_rh_lh_are_counted_not_processed(inbox):
    drive, _ = inbox
    for n in range(5):
        drive.add("root", f"x{n}", n)

    r = _poll(drive)

    assert (r.judged, r.unsorted) == (0, 5) and _rows() == {}


def test_upload_parts_carry_their_side_in_the_name():
    assert part_side.side_of("field/up-rh-20261111-130500") == "RH"
    assert part_side.side_of("field/up-lh-20261111-130500-2") == "LH"
    assert part_side.side_of("field/upgrade-part") is None


def test_google_drive_client_reads_folders_and_times():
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
    assert p1.uploaded_at == dt.datetime(2026, 11, 11, 5, 0, 0, tzinfo=dt.timezone.utc)
    assert p2.taken_at == p2.uploaded_at, "EXIF 가 없으면 올라온 시각을 촬영 시각으로 쓴다"
    assert drive.download("p1") == b"bytes"


def test_inbox_api_is_manager_only_and_reports_why_it_is_off(people, inbox):
    drive, _ = inbox
    ids = drive.add_sample("RH", "a", 0)
    _poll(drive)

    assert login_as(people, "worker").get("/api/drive-inbox").status_code == 403
    m = login_as(people, "manager")
    out = m.get("/api/drive-inbox").json()
    assert out["enabled"] is False and out["disabled_reason"], (
        "테스트 환경에는 서비스 계정 키가 없다"
    )
    assert out["photos_per_sample"] == 5
    assert out["counts"]["DONE"] >= 5
    assert set(ids) <= {f["file_id"] for f in out["recent"]}
    assert m.post("/api/drive-inbox/poll").status_code == 409
