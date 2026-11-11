"""Drive 수신함 — 휴대폰으로 찍어 Google Drive 에 올린 사진을 가져와 판정한다 (11-11, 입력 소스 어댑터 FR-12).

흐름: 수신 폴더의 `RH` · `LH` 하위 폴더를 N초마다 본다 → 새 사진을 촬영 시각 순으로 읽는다 →
바운딩 박스 모델로 비드를 찾아 자른다 → 부품 1개(사진 2장 = 비드 3개 + 2개)를 샘플 한 행으로 만들고
`judge_sample` 로 세트 판정한다. 판정은 화면의 이력·TASK·알림에 다른 판정과 똑같이 나타난다.

규칙 (11-11 사용자 결정)
- **좌우는 올린 폴더가 정한다.** 새로 찍은 부품은 부품표에 없다. 부품 번호를 `up-rh-…` · `up-lh-…` 로 지어
  `part_side.side_of` 가 읽게 한다.
- **부품 1개 = 사진 2장, 순서는 「비드 3개 사진 → 비드 2개 사진」.** (`DRIVE_BEADS_PER_PHOTO=3,2`)
  순서를 엄격히 보는 이유: 한 장이 빠졌을 때 뒤의 부품들이 한 칸씩 밀려 **다른 부품끼리 묶이는 것**을 막는다.
  첫 장 자리에 비드 수가 안 맞는 사진이 오면 그 한 장만 보류하고 다음 사진부터 다시 맞춘다.
  휴대폰 업로드는 찍은 순서대로 도착하지 않으므로, 찍은 지 `DRIVE_SETTLE_SEC` 초가 안 된 사진은 보류를 미룬다.
- **안 맞으면 판정하지 않고 보류(HOLD)** — 비드 수가 다르거나, 짝이 될 사진이 `DRIVE_PAIR_WAIT_MIN` 분 안에 안 온 사진.
  틀린 묶음으로 판정하는 것보다 사람이 보는 편이 낫다.
- **Drive 는 읽기만 한다.** 처리한 파일은 `drive_inbox_file` 표가 기억한다 — 폴더를 옮기거나 지우지 않는다.
  서비스 계정에는 폴더 「뷰어」 권한이면 된다.
- 원본 2장과 자른 5장은 `FIELD_DATA_ROOT/uploads/<부품>/` 에 둔다 (서버 로컬 — BR-01). 자른 사진은 판정 때
  박스를 다시 찾지 않는다(`ml_bridge.CROPPED_DIR`).

켜는 조건: `DRIVE_INBOX_FOLDER_ID` · `GOOGLE_SERVICE_ACCOUNT_FILE` · `FIELD_DATA_ROOT` · `BBOX_WEIGHTS` 가 다 있을 때.
하나라도 없으면 러너는 돌지 않고 `/api/drive-inbox` 가 이유를 알려 준다.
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
# 사진 순서대로의 비드 수. 합이 부품 1개의 비드 수다
BEADS_PER_PHOTO = tuple(int(v) for v in env("DRIVE_BEADS_PER_PHOTO", "3,2").split(","))
# 첫 장만 올라온 채 이 시간이 지나면 보류한다
PAIR_WAIT_MIN = float(env("DRIVE_PAIR_WAIT_MIN", "10"))
# 보류를 확정하기 전에 기다리는 시간. 휴대폰 업로드는 찍은 순서대로 도착하지 않는다 — 늦게 올라온 짝을
# 놓치고 성급히 보류하지 않게, 찍은 지 이만큼 지난 사진만 보류한다
SETTLE_SEC = float(env("DRIVE_SETTLE_SEC", "60"))
# 비드로 치는 박스의 최소 신뢰도. 판정 경로(사진당 1개, conf 0.01 풀)와 달리 개수를 세므로 높게 둔다
BBOX_CONF = float(env("DRIVE_BBOX_CONF", "0.25"))

KST = dt.timezone(dt.timedelta(hours=9))
UPLOAD_SPLIT = "UPLOAD"  # weld_sample.split — 스트림 시연 풀에서 빼는 표시 (services/stream.py)
SCOPE = "https://www.googleapis.com/auth/drive.readonly"
API = "https://www.googleapis.com/drive/v3/files"


# ── Drive 읽기 ─────────────────────────────────────────────────────
@dataclass(frozen=True)
class DriveFile:
    file_id: str
    name: str
    taken_at: dt.datetime  # 촬영 시각(EXIF). 없으면 Drive 에 올라온 시각


class Drive(Protocol):
    def subfolders(self, folder_id: str) -> dict[str, str]: ...
    def images(self, folder_id: str) -> list[DriveFile]: ...
    def download(self, file_id: str) -> bytes: ...


def taken_at_of(meta: dict) -> dt.datetime:
    """Drive 파일 메타 → 촬영 시각. EXIF 시각(`2026:11:09 13:05:23`, 시간대 없음 — 현장 시각으로 본다)이 먼저다."""
    exif = (meta.get("imageMediaMetadata") or {}).get("time")
    if exif:
        try:
            return dt.datetime.strptime(exif, "%Y:%m:%d %H:%M:%S").replace(tzinfo=KST)
        except ValueError:
            pass
    return dt.datetime.fromisoformat(meta["createdTime"].replace("Z", "+00:00"))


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
        return [DriveFile(r["id"], r["name"], taken_at_of(r)) for r in rows]

    def download(self, file_id: str) -> bytes:
        r = self._http.get(
            f"{API}/{file_id}",
            params={"alt": "media", "supportsAllDrives": "true"},
            headers=self._headers(),
        )
        r.raise_for_status()
        return r.content


# ── 사진 한 장 준비 ────────────────────────────────────────────────
@dataclass
class Photo:
    file: DriveFile
    data: bytes  # 원본 그대로
    image: object  # EXIF 회전을 바로잡은 PIL 이미지
    boxes: list[list[float]]  # 비드 박스(정규화 xyxy), 늘어선 순서


def _prepare(drive: Drive, f: DriveFile) -> Photo:
    from PIL import Image, ImageOps

    data = drive.download(f.file_id)
    with Image.open(io.BytesIO(data)) as raw:
        im = ImageOps.exif_transpose(raw).convert("RGB")
    boxes = ml_bridge.bead_boxes(im, BBOX_CONF)
    if boxes is None:
        raise RuntimeError("바운딩 박스 모델이 없습니다 (BBOX_WEIGHTS)")
    return Photo(f, data, im, boxes)


# ── 한 번 훑기 ─────────────────────────────────────────────────────
@dataclass
class PollResult:
    judged: int = 0  # 판정으로 간 부품 수
    held: int = 0  # 보류한 사진 수
    waiting: int = 0  # 짝을 기다리는 사진 수
    errors: int = 0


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


def _ingest(db: Session, side: str, process_id: int, photos: list[Photo]) -> int:
    """사진 묶음 = 부품 1개 → 파일 저장 · 샘플 행 · 세트 판정. 판정 ID 를 돌려준다."""
    part = _part_no(db, side, photos[0].file.taken_at)
    folder = Path(config.FIELD_DATA_ROOT) / ml_bridge.CROPPED_DIR / part
    folder.mkdir(parents=True, exist_ok=True)
    rel = f"{config.FIELD_PREFIX}{ml_bridge.CROPPED_DIR}/{part}"
    paths: list[str] = []
    for n, photo in enumerate(photos, start=1):
        suffix = Path(photo.file.name).suffix.lower() or ".jpg"
        (folder / f"src_{n}{suffix}").write_bytes(photo.data)  # 원본 보존 — 다시 자를 수 있게
        for box in photo.boxes:
            crop = ml_bridge.crop_image(
                photo.image, ml_bridge.derive_crop_n(box, *photo.image.size)
            )
            name = f"bead_{len(paths) + 1}.jpg"
            crop.save(folder / name, "JPEG", quality=95)
            paths.append(f"{rel}/{name}")

    sample = WeldSample(
        sample_id=config.FIELD_PREFIX + part,
        batch_id=part,  # 현장 데이터의 분할 단위 = 부품 (BR-02)
        category=None,  # 정답 라벨이 없다
        split=UPLOAD_SPLIT,
        image_paths=paths,
    )
    db.add(sample)
    db.flush()  # 판정 행이 이 샘플을 참조한다 — 먼저 넣는다
    rows = [_record(db, side, p.file, "DONE", sample_id=sample.sample_id) for p in photos]
    judged = judge_sample(db, sample, process_id)  # 커밋한다
    for row in rows:
        row.inspection_id = judged.inspection.inspection_id
    db.commit()
    return judged.inspection.inspection_id


def poll_once(
    db: Session,
    drive: Drive,
    cache: dict[str, Photo] | None = None,
    now: dt.datetime | None = None,
) -> PollResult:
    """수신함을 한 번 훑는다. `cache` 는 짝을 기다리는 사진을 다음 훑기까지 들고 있는다(다시 받지 않게)."""
    cache = cache if cache is not None else {}
    now = now or dt.datetime.now(dt.timezone.utc)
    result = PollResult()
    folders = {name.upper(): fid for name, fid in drive.subfolders(FOLDER_ID).items()}
    process_of = {code: pid for pid, code in part_side.process_codes(db).items()}
    for side in part_side.SIDES:
        if side in folders and side in process_of:
            _poll_side(db, drive, side, folders[side], process_of[side], cache, now, result)
    return result


def _poll_side(
    db: Session,
    drive: Drive,
    side: str,
    folder_id: str,
    process_id: int,
    cache: dict[str, Photo],
    now: dt.datetime,
    result: PollResult,
) -> None:
    """한쪽(RH 또는 LH) 폴더의 새 사진을 촬영 순으로 읽어 부품 단위로 묶는다."""
    seen = set(db.scalars(select(DriveInboxFile.file_id).where(DriveInboxFile.side == side)))
    files = sorted(
        (f for f in drive.images(folder_id) if f.file_id not in seen),
        key=lambda f: (f.taken_at, f.name),
    )

    def photo(f: DriveFile) -> Photo | None:
        if f.file_id not in cache:
            try:
                cache[f.file_id] = _prepare(drive, f)
            except Exception as exc:  # 깨진 파일·내려받기 실패 — 그 한 장만 기록하고 넘어간다
                log.warning("Drive 사진 %s 준비 실패: %s", f.name, exc)
                _record(db, side, f, "ERROR", str(exc)[:500])
                db.commit()
                result.errors += 1
                return None
        return cache[f.file_id]

    def hold(f: DriveFile, note: str) -> bool:
        """보류로 확정한다. 아직 갓 찍은 사진이면 확정을 미루고 False (다음 훑기에 다시 본다)."""
        if (now - f.taken_at).total_seconds() < SETTLE_SEC:
            result.waiting += 1
            return False
        _record(db, side, f, "HOLD", note)
        db.commit()
        cache.pop(f.file_id, None)
        result.held += 1
        return True

    first_n = BEADS_PER_PHOTO[0]
    i = 0
    while i < len(files):
        first = photo(files[i])
        if first is None:
            i += 1
            continue
        if len(first.boxes) != first_n:
            if not hold(
                files[i],
                f"첫 사진 자리에 비드 {len(first.boxes)}개 사진 — 비드 {first_n}개 사진이 먼저 와야 합니다",
            ):
                return  # 순서가 중요하다 — 이 사진이 정리될 때까지 뒤를 보지 않는다
            i += 1
            continue
        # 뒤따르는 사진이 순서대로 맞는지 본다
        group, problem = [first], None
        for k, want in enumerate(BEADS_PER_PHOTO[1:], start=1):
            if i + k >= len(files):
                problem = "wait"
                break
            nxt = photo(files[i + k])
            if nxt is None:
                problem = "짝이 되는 사진을 읽지 못했습니다"
                break
            if len(nxt.boxes) != want:
                problem = f"다음 사진의 비드가 {len(nxt.boxes)}개 — {want}개여야 짝이 됩니다"
                break
            group.append(nxt)
        if problem == "wait":
            if (now - files[i].taken_at).total_seconds() / 60 > PAIR_WAIT_MIN:
                _record(
                    db,
                    side,
                    files[i],
                    "HOLD",
                    f"짝이 되는 사진이 {PAIR_WAIT_MIN:g}분 안에 올라오지 않았습니다",
                )
                db.commit()
                cache.pop(files[i].file_id, None)
                result.held += 1
            else:
                result.waiting += 1
            return  # 뒤에 사진이 없다
        if problem:
            if not hold(files[i], problem):
                return
            i += 1  # 다음 사진부터 다시 맞춘다
            continue
        try:
            _ingest(db, side, process_id, group)
            result.judged += 1
        except Exception as exc:
            db.rollback()
            log.exception("Drive 부품 판정 실패 (%s)", files[i].name)
            for p in group:
                _record(db, side, p.file, "ERROR", str(exc)[:500])
            db.commit()
            result.errors += 1
        for p in group:
            cache.pop(p.file.file_id, None)
        i += len(group)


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
        self._cache: dict[str, Photo] = {}
        self._drive: Drive | None = None

    def start_if_enabled(self) -> None:
        if disabled_reason() or (self._thread and self._thread.is_alive()):
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="drive-inbox", daemon=True)
        self._thread.start()
        self.status.running = True

    def poll_now(self) -> PollResult:
        with self._lock:
            if self._drive is None:
                self._drive = GoogleDrive(KEY_FILE)
            try:
                with SessionLocal() as db:
                    self.status.last = poll_once(db, self._drive, self._cache)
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
