"""Drive 수신함 — 휴대폰으로 찍어 Google Drive 에 올린 사진을 가져와 판정한다 (11-11, 입력 소스 어댑터 FR-12).

흐름: 수신 폴더(`WeldingData`)의 `RH` · `LH` 하위 폴더를 N초마다 본다 → 새 사진을 촬영 시각 순으로
**5장씩 묶어 샘플 1개**로 만든다 → 사진마다 바운딩 박스 모델로 비드를 잘라 `judge_sample` 로 세트 판정한다.
판정은 화면의 이력·TASK·알림에 다른 판정과 똑같이 나타난다.

규칙 (11-11 사용자 결정 — 처음 만든 「사진 2장에 비드 3 + 2」 방식에서 바꿈)
- **샘플 1개 = 사진 5장, 사진 1장 = 비드 1개** (`DRIVE_PHOTOS_PER_SAMPLE=5`). 찍은 순서가 비드 순번(1~5)이다.
- **좌우는 올린 폴더가 정한다.** 새로 찍은 부품은 부품표에 없다. 부품 번호를 `up-rh-…` · `up-lh-…` 로 지어
  `part_side.side_of` 가 읽게 한다. 수신 폴더 바로 아래(RH·LH 밖)에 올린 사진은 좌우를 몰라 처리하지 않고
  `unsorted` 로 센다.
- **폴더가 조용해진 뒤에 묶는다.** 휴대폰 업로드는 찍은 순서대로 도착하지 않는다 — 마지막 파일이 올라온 지
  `DRIVE_SETTLE_SEC` 초가 지나야 그 폴더를 묶는다(한창 올라오는 중에 5장을 잘못 끊지 않게).
- **안 맞으면 판정하지 않고 보류(HOLD)** — 5장이 안 채워진 채 `DRIVE_WAIT_MIN` 분이 지난 나머지, 한 묶음의
  촬영 간격이 `DRIVE_SPAN_MIN` 분을 넘는 경우(다른 부품이 섞였다고 본다 — 첫 장만 보류하고 다음 사진부터 다시 묶는다),
  비드를 못 찾은 사진이 낀 묶음. 틀린 묶음으로 판정하는 것보다 사람이 보는 편이 낫다.
  **한 장이 빠지면 그 뒤가 한 칸씩 밀린다** — 사진 수만으로는 알 수 없으니 5장을 한 번에 올리는 것이 원칙이다.
- **Drive 는 읽기만 한다.** 처리한 파일은 `drive_inbox_file` 표가 기억한다 — 폴더를 옮기거나 지우지 않는다.
  서비스 계정에는 폴더 「뷰어」 권한이면 된다.
- 원본 5장(`src_n`)과 자른 5장(`bead_n`)을 `FIELD_DATA_ROOT/uploads/<부품>/` 에 둔다 (서버 로컬 — BR-01).
  자른 사진은 판정 때 박스를 다시 찾지 않는다(`ml_bridge.CROPPED_DIR`).

켜는 조건: `DRIVE_INBOX_FOLDER_ID` · `GOOGLE_SERVICE_ACCOUNT_FILE` · `FIELD_DATA_ROOT` · `BBOX_WEIGHTS` 가 다 있을 때.
하나라도 없으면 러너는 돌지 않고 `/api/drive-inbox` 가 이유를 알려 준다.

훑는 방법은 둘이다 (11-12): ① 러너가 `DRIVE_POLL_SEC` 초마다 — `0` 이면 러너를 띄우지 않는다(수동 전용)
② 화면의 「시연 ▾ → Drive 사진 가져와 판정」 = `POST /api/drive-inbox/poll`. 사람이 누른 것은 "다 올렸다"는 뜻이라
조용해지기를 기다리지 않고(`force`) 바로 묶는다. 시연 영상처럼 누른 순간에 판정이 도착해야 하면 ①을 끈다.
"""

from __future__ import annotations

import datetime as dt
import io
import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.db.models import DriveInboxFile, WeldSample
from app.db.session import SessionLocal
from app.env import env
from app.services import ml_bridge, part_side
from app.services.inspections import judge_sample

log = logging.getLogger(__name__)

FOLDER_ID = env("DRIVE_INBOX_FOLDER_ID")
KEY_FILE = env("GOOGLE_SERVICE_ACCOUNT_FILE")
POLL_SEC = float(env("DRIVE_POLL_SEC", "20"))
PHOTOS_PER_SAMPLE = int(env("DRIVE_PHOTOS_PER_SAMPLE", "5"))
# 마지막 파일이 올라온 뒤 이만큼 조용해야 그 폴더를 묶는다 — 올라오는 중에 끊지 않게
SETTLE_SEC = float(env("DRIVE_SETTLE_SEC", "30"))
# 묶음이 안 채워진 채 이 시간이 지나면 남은 사진을 보류한다
WAIT_MIN = float(env("DRIVE_WAIT_MIN", "10"))
# 한 샘플의 사진들이 찍힌 시간 폭의 상한. 넘으면 다른 부품이 섞인 것으로 본다
SPAN_MIN = float(env("DRIVE_SPAN_MIN", "10"))

KST = dt.timezone(dt.timedelta(hours=9))
UPLOAD_SPLIT = "UPLOAD"  # weld_sample.split — 스트림 시연 풀에서 빼는 표시 (services/stream.py)
SCOPE = "https://www.googleapis.com/auth/drive.readonly"
API = "https://www.googleapis.com/drive/v3/files"


# ── Drive 읽기 ─────────────────────────────────────────────────────
@dataclass(frozen=True)
class DriveFile:
    file_id: str
    name: str
    taken_at: dt.datetime  # 촬영 시각(EXIF). 없으면 올라온 시각
    uploaded_at: dt.datetime  # Drive 에 올라온 시각


class Drive(Protocol):
    def subfolders(self, folder_id: str) -> dict[str, str]: ...
    def images(self, folder_id: str) -> list[DriveFile]: ...
    def download(self, file_id: str) -> bytes: ...


def times_of(meta: dict) -> tuple[dt.datetime, dt.datetime]:
    """Drive 파일 메타 → (촬영 시각, 올라온 시각). 촬영 시각은 EXIF(`2026:11:09 13:05:23`, 시간대 없음 —
    현장 시각으로 본다)가 먼저고, 없으면 올라온 시각이다."""
    uploaded = dt.datetime.fromisoformat(meta["createdTime"].replace("Z", "+00:00"))
    exif = (meta.get("imageMediaMetadata") or {}).get("time")
    if exif:
        try:
            return dt.datetime.strptime(exif, "%Y:%m:%d %H:%M:%S").replace(tzinfo=KST), uploaded
        except ValueError:
            pass
    return uploaded, uploaded


class GoogleDrive:
    """Drive API v3 를 서비스 계정으로 읽는다. 토큰만 google-auth 로 받고 호출은 httpx 다."""

    def __init__(self, key_file: str, client: httpx.Client | None = None) -> None:
        self._key_file = key_file
        self._creds = None
        self._http = client or httpx.Client(timeout=60)

    def _headers(self) -> dict[str, str]:
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account

        if self._creds is None:
            self._creds = service_account.Credentials.from_service_account_file(
                self._key_file, scopes=[SCOPE]
            )
        if not self._creds.valid:
            self._creds.refresh(Request())
        return {"Authorization": f"Bearer {self._creds.token}"}

    def _list(self, query: str, fields: str) -> list[dict]:
        out: list[dict] = []
        token: str | None = None
        while True:
            params = {
                "q": query,
                "fields": f"nextPageToken, files({fields})",
                "pageSize": "200",
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            }
            if token:
                params["pageToken"] = token
            r = self._http.get(API, params=params, headers=self._headers())
            r.raise_for_status()
            body = r.json()
            out.extend(body.get("files", []))
            token = body.get("nextPageToken")
            if not token:
                return out

    def subfolders(self, folder_id: str) -> dict[str, str]:
        rows = self._list(
            f"'{folder_id}' in parents and trashed = false "
            "and mimeType = 'application/vnd.google-apps.folder'",
            "id, name",
        )
        return {r["name"]: r["id"] for r in rows}

    def images(self, folder_id: str) -> list[DriveFile]:
        rows = self._list(
            f"'{folder_id}' in parents and trashed = false and mimeType contains 'image/'",
            "id, name, createdTime, imageMediaMetadata(time)",
        )
        return [DriveFile(r["id"], r["name"], *times_of(r)) for r in rows]

    def download(self, file_id: str) -> bytes:
        r = self._http.get(
            f"{API}/{file_id}",
            params={"alt": "media", "supportsAllDrives": "true"},
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.content


# ── 한 번 훑기 ─────────────────────────────────────────────────────
@dataclass
class PollResult:
    judged: int = 0  # 판정으로 간 샘플 수
    held: int = 0  # 보류한 사진 수
    waiting: int = 0  # 묶이기를 기다리는 사진 수
    errors: int = 0
    # RH·LH 밖(수신 폴더 바로 아래)에 올라온 사진 수 — 좌우를 몰라 처리하지 않는다
    unsorted: int = 0
    # 이번에 만든 판정 — 화면이 바로 띄운다
    inspection_ids: list[int] = field(default_factory=list)


def _record(
    db: Session, side: str, f: DriveFile, status: str, note: str | None = None, **kw
) -> DriveInboxFile:
    row = DriveInboxFile(
        file_id=f.file_id,
        name=f.name[:255],
        side=side,
        taken_at=f.taken_at,
        status=status,
        note=note,
        **kw,
    )
    db.add(row)
    return row


def _part_no(db: Session, side: str, taken_at: dt.datetime) -> str:
    """`up-rh-20261111-130501` — 좌우와 첫 사진의 촬영 시각. 같은 초에 겹치면 -2, -3 …"""
    base = f"{part_side.UPLOAD_PREFIX}{side.lower()}-{taken_at.astimezone(KST):%Y%m%d-%H%M%S}"
    part, n = base, 1
    while db.get(WeldSample, config.FIELD_PREFIX + part) is not None:
        n += 1
        part = f"{base}-{n}"
    return part


class NoBead(Exception):
    """묶음 안의 사진에서 비드를 찾지 못했다 — 판정하지 않고 묶음을 보류한다."""


def _ingest(db: Session, drive: Drive, side: str, process_id: int, files: list[DriveFile]) -> int:
    """사진 묶음 = 샘플 1개 → 비드 자르기 · 파일 저장 · 샘플 행 · 세트 판정. 판정 ID 를 돌려준다."""
    from PIL import Image, ImageOps
    from pillow_heif import register_heif_opener

    register_heif_opener()  # 아이폰 기본 형식(HEIC)도 연다. 여러 번 불러도 된다

    crops = []
    for n, f in enumerate(files, start=1):
        data = drive.download(f.file_id)
        with Image.open(io.BytesIO(data)) as raw:
            im = ImageOps.exif_transpose(raw).convert("RGB")
        box = ml_bridge.bead_box(im)
        if box is None:
            raise NoBead(f"{n}번째 사진({f.name})에서 비드를 찾지 못했습니다")
        crop = ml_bridge.crop_image(im, ml_bridge.derive_crop_n(box, *im.size))
        crops.append((f, data, crop))

    part = _part_no(db, side, files[0].taken_at)
    folder = Path(config.FIELD_DATA_ROOT) / ml_bridge.CROPPED_DIR / part
    folder.mkdir(parents=True, exist_ok=True)
    rel = f"{config.FIELD_PREFIX}{ml_bridge.CROPPED_DIR}/{part}"
    paths: list[str] = []
    for n, (f, data, crop) in enumerate(crops, start=1):
        suffix = Path(f.name).suffix.lower() or ".jpg"
        (folder / f"src_{n}{suffix}").write_bytes(data)  # 원본 보존 — 다시 자를 수 있게
        crop.save(folder / f"bead_{n}.jpg", "JPEG", quality=95)
        paths.append(f"{rel}/bead_{n}.jpg")

    sample = WeldSample(
        sample_id=config.FIELD_PREFIX + part,
        batch_id=part,  # 현장 데이터의 분할 단위 = 부품 (BR-02)
        category=None,  # 정답 라벨이 없다
        split=UPLOAD_SPLIT,
        image_paths=paths,
    )
    db.add(sample)
    db.flush()  # 판정 행이 이 샘플을 참조한다 — 먼저 넣는다
    rows = [_record(db, side, f, "DONE", sample_id=sample.sample_id) for f in files]
    judged = judge_sample(db, sample, process_id)  # 커밋한다
    for row in rows:
        row.inspection_id = judged.inspection.inspection_id
    db.commit()
    return judged.inspection.inspection_id


def poll_once(
    db: Session, drive: Drive, now: dt.datetime | None = None, *, force: bool = False
) -> PollResult:
    """수신함을 한 번 훑는다. `force` 면 폴더가 조용해지기를 기다리지 않는다(사람이 "지금"을 눌렀을 때)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    result = PollResult()
    folders = {name.upper(): fid for name, fid in drive.subfolders(FOLDER_ID).items()}
    process_of = {code: pid for pid, code in part_side.process_codes(db).items()}
    result.unsorted = len(drive.images(FOLDER_ID))
    for side in part_side.SIDES:
        if side in folders and side in process_of:
            _poll_side(db, drive, side, folders[side], process_of[side], now, result, force)
    return result


def _poll_side(
    db: Session,
    drive: Drive,
    side: str,
    folder_id: str,
    process_id: int,
    now: dt.datetime,
    result: PollResult,
    force: bool = False,
) -> None:
    """한쪽(RH 또는 LH) 폴더의 새 사진을 촬영 순으로 N장씩 묶는다."""
    seen = set(db.scalars(select(DriveInboxFile.file_id).where(DriveInboxFile.side == side)))
    files = sorted(
        (f for f in drive.images(folder_id) if f.file_id not in seen),
        key=lambda f: (f.taken_at, f.name),
    )
    if not files:
        return
    newest = max(f.uploaded_at for f in files)
    if not force and (now - newest).total_seconds() < SETTLE_SEC:
        result.waiting += len(files)  # 아직 올라오는 중일 수 있다
        return

    def hold(fs: list[DriveFile], note: str) -> None:
        for f in fs:
            _record(db, side, f, "HOLD", note)
        db.commit()
        result.held += len(fs)

    n = PHOTOS_PER_SAMPLE
    i = 0
    while i + n <= len(files):
        group = files[i : i + n]
        span_min = (group[-1].taken_at - group[0].taken_at).total_seconds() / 60
        if span_min > SPAN_MIN:
            hold(
                group[:1],
                f"같은 샘플의 {n}장으로 보기에는 촬영 간격이 깁니다 ({span_min:.0f}분) — 다음 사진부터 다시 묶습니다",
            )
            i += 1
            continue
        try:
            result.inspection_ids.append(_ingest(db, drive, side, process_id, group))
            result.judged += 1
        except NoBead as exc:
            db.rollback()
            hold(group, str(exc))
        except Exception as exc:  # 깨진 파일·내려받기 실패·모델 오류 — 이 묶음만 기록하고 넘어간다
            db.rollback()
            log.exception("Drive 샘플 판정 실패 (%s)", group[0].name)
            for f in group:
                _record(db, side, f, "ERROR", str(exc)[:500])
            db.commit()
            result.errors += len(group)
        i += n

    rest = files[i:]
    if rest:
        if (now - newest).total_seconds() / 60 > WAIT_MIN:
            hold(rest, f"{n}장이 채워지지 않았습니다 ({len(rest)}장만 올라옴, {WAIT_MIN:g}분 대기)")
        else:
            result.waiting += len(rest)


# ── 러너 ───────────────────────────────────────────────────────────
def disabled_reason() -> str | None:
    """켜지지 않는 이유. 다 갖춰졌으면 None."""
    if not FOLDER_ID:
        return "DRIVE_INBOX_FOLDER_ID 가 없습니다"
    if not KEY_FILE or not Path(KEY_FILE).is_file():
        return "서비스 계정 키 파일이 없습니다 (GOOGLE_SERVICE_ACCOUNT_FILE)"
    if not config.FIELD_DATA_ROOT:
        return "FIELD_DATA_ROOT 가 없습니다"
    if not ml_bridge.BBOX_WEIGHTS:
        return "바운딩 박스 가중치가 없습니다 (BBOX_WEIGHTS)"
    return None


@dataclass
class InboxStatus:
    running: bool = False
    last_poll_at: dt.datetime | None = None
    last_error: str | None = None
    last: PollResult = field(default_factory=PollResult)


class InboxRunner:
    """프로세스에 하나. 켜는 조건이 갖춰졌을 때만 서버 시작과 함께 돈다."""

    def __init__(self) -> None:
        self.status = InboxStatus()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()  # 주기 훑기와 「지금 훑기」가 겹치지 않게
        self._drive: Drive | None = None

    def start_if_enabled(self) -> None:
        """주기 훑기를 띄운다. `DRIVE_POLL_SEC=0` 이면 띄우지 않는다 — 화면에서 누를 때만 훑는다."""
        if disabled_reason() or POLL_SEC <= 0 or (self._thread and self._thread.is_alive()):
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="drive-inbox", daemon=True)
        self._thread.start()
        self.status.running = True

    def poll_now(self, *, force: bool = False) -> PollResult:
        with self._lock:
            if self._drive is None:
                self._drive = GoogleDrive(KEY_FILE)
            try:
                with SessionLocal() as db:
                    self.status.last = poll_once(db, self._drive, force=force)
                self.status.last_error = None
            except Exception as exc:
                log.exception("Drive 수신함 훑기 실패")
                self.status.last_error = str(exc)[:500]
                raise
            finally:
                self.status.last_poll_at = dt.datetime.now(dt.timezone.utc)
            return self.status.last

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.poll_now()
            except Exception:
                pass  # 기록은 poll_now 가 했다. 다음 주기에 다시 본다
            self._stop.wait(POLL_SEC)
        self.status.running = False


runner = InboxRunner()
