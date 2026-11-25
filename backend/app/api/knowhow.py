"""노하우 입력·저장(FR-09). RAG는 defect_codes 배열로 1차 필터 후 embedding으로
2차 검색한다(설계서 3.7) — 이번엔 1차 필터까지만 다룬다.

`embedding`(11-03)은 등록·수정 때 `services/similar_cases.embed_knowhow` 가 채운다 — 로컬
`intfloat/multilingual-e5-base`(services/embeddings.py). 모델이 없으면 비워 두고 검색은 코드 필터로 돈다.
옛 글은 `scripts/embed_knowhow.py` 로 따라잡는다. 검색은 `GET /api/inspections/{id}/similar`.

수정·삭제(FR-07, 10-21)는 **본인 글 또는 관리자**만 — 최종 HTML 의 `canEditK` 와 같다.

번역(10-29, API_REQUESTS.md 12절): 전체 공지와 같은 방식. 등록·수정 때 제목·본문과 `conditions` 의
situation·judgment·caution·other 를 작성자 계정 언어에서 나머지 지원 언어로 외부 번역 API
(services/translate.py)로 바꿔 `translations` 에 담는다. 실패한 칸·키 없음은 넣지 않는다 —
화면은 있는 칸만 번역문을 크게·원문을 작게, 없으면 원문만 보인다. source_lang 은 서버가 정한다.
"""

from __future__ import annotations

import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from app import config
from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import AppUser, Knowhow, KnowhowPhoto
from app.schemas.knowhow import KnowhowCreate, KnowhowOut, KnowhowPhotoOut, KnowhowUpdate
from app.services import similar_cases, translate
from app.services.languages import SUPPORTED_LANGUAGES

router = APIRouter(prefix="/api/knowhow", tags=["knowhow"])

# 직접 올린 사진 (11-06, 소민 요청 A3): 장당 5MB · 글당 5장 · jpg/png. 종류는 헤더가 아니라 파일 머리 바이트로 본다
MAX_PHOTOS = 5
MAX_PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {b"\xff\xd8\xff": ("image/jpeg", "jpg"), b"\x89PNG": ("image/png", "png")}

# conditions 안에서 번역하는 글 칸. 나머지(source·material·thickness·current·voltage·gas·result·photos)는
# 작업 ID·숫자·코드값·사진이라 번역하지 않는다 (12절)
TRANSLATED_CONDITION_KEYS = ("situation", "judgment", "caution", "other")
# 글 1건 = 언어 3개 × 최대 6칸 = 18번 호출. 한꺼번에 다 띄우지 않고 이 수만큼만 동시에 부른다
TRANSLATE_WORKERS = 10


def _texts(k: Knowhow) -> dict[str, str]:
    """번역할 칸 → 원문. 비어 있는 칸은 뺀다."""
    texts: dict[str, object] = {"title": k.title, "content": k.content}
    for key in TRANSLATED_CONDITION_KEYS:
        texts[key] = (k.conditions or {}).get(key)
    return {f: v.strip() for f, v in texts.items() if isinstance(v, str) and v.strip()}


def _translations(k: Knowhow, source: str) -> dict[str, dict[str, str]]:
    """원문 언어를 뺀 지원 언어 × 글 칸. 실패(키 없음·API 오류)한 칸은 넣지 않는다."""
    texts = _texts(k)
    targets = [lang for lang in SUPPORTED_LANGUAGES if lang != source]
    jobs = [(lang, field, text) for lang in targets for field, text in texts.items()]

    def one(job: tuple[str, str, str]) -> tuple[str, str, str | None]:
        lang, field, text = job
        try:
            return lang, field, translate.translate(text, source, lang, kind="knowhow")
        except translate.TranslateError:
            return lang, field, None

    out: dict[str, dict[str, str]] = {lang: {} for lang in targets}
    if jobs:
        with ThreadPoolExecutor(max_workers=min(TRANSLATE_WORKERS, len(jobs))) as pool:
            for lang, field, result in pool.map(one, jobs):
                if result:
                    out[lang][field] = result
    return out


def _kept(new: dict[str, dict[str, str]], k: Knowhow, before: tuple) -> dict[str, dict[str, str]]:
    """수정 때 번역에 실패한 칸은 고치기 전 번역을 지킨다 — 실패하면 있던 번역이 통째로 지워졌다
    (OpenAI 장애 때, 11-25 점검 1-5). 원문이 그대로인 칸만이다. 바뀐 칸의 옛 번역을 남기면 고친 글 옆에
    옛 글의 번역이 보인다. `before` 는 고치기 전의 (원문 언어, 칸별 원문, 번역)."""
    old_source, old_texts, old = before
    if old_source != k.source_language:
        return new
    for lang, fields in new.items():
        for field, text in _texts(k).items():
            was = (old.get(lang) or {}).get(field)
            if field not in fields and was and old_texts.get(field) == text:
                fields[field] = was
    return new


def _photo_url(p: KnowhowPhoto) -> str:
    return f"/api/knowhow/{p.knowhow_id}/photos/{p.photo_id}"


def _photos_of(db: DbDep, knowhow_ids: list[int]) -> dict[int, list[KnowhowPhoto]]:
    """글 → 사진 행(올린 순). 목록 전체를 질의 한 번으로."""
    out: dict[int, list[KnowhowPhoto]] = {}
    if not knowhow_ids:
        return out
    for p in db.scalars(
        select(KnowhowPhoto)
        .where(KnowhowPhoto.knowhow_id.in_(knowhow_ids))
        .order_by(KnowhowPhoto.photo_id)
    ):
        out.setdefault(p.knowhow_id, []).append(p)
    return out


def _to_out(k: Knowhow, author_name: str, photos: list[KnowhowPhoto] = ()) -> KnowhowOut:
    return KnowhowOut(
        knowhow_id=k.knowhow_id,
        author_id=k.author_id,
        author_name=author_name,
        title=k.title,
        content=k.content,
        conditions=k.conditions,
        defect_codes=k.defect_codes,
        created_at=k.created_at,
        source_lang=k.source_language,
        translations=dict(k.translations or {}),
        photos=[KnowhowPhotoOut(photo_id=p.photo_id, url=_photo_url(p)) for p in photos],
    )


def _media_root() -> Path:
    return Path(config.KNOWHOW_MEDIA_ROOT).resolve()


def _photo_path(p: KnowhowPhoto) -> Path:
    return _media_root() / p.rel_path


def _remove_files(photos: list[KnowhowPhoto]) -> None:
    for p in photos:
        _photo_path(p).unlink(missing_ok=True)


def _editable(db: DbDep, knowhow_id: int, who: CurrentUser) -> Knowhow:
    """있는 글이고, 본인 글이거나 관리자여야 한다. 404 → 403 순서로 본다."""
    knowhow = db.get(Knowhow, knowhow_id)
    if knowhow is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "현장 지식을 찾을 수 없습니다")
    if not who.principal.is_manager and knowhow.author_id != who.user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "본인 글만 고칠 수 있습니다")
    return knowhow


def _selected_author(
    db: DbDep, who: CurrentUser, author_id: int | None, existing_author_id: int | None = None
) -> AppUser:
    """본인 또는 관리자를 선택하며, 수정에서 기존 작성자 유지는 허용한다."""
    selected_id = author_id if author_id is not None else existing_author_id
    if selected_id is None or selected_id == who.user.user_id:
        return who.user
    author = db.get(AppUser, selected_id)
    if author is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "없는 작성자입니다")
    if author.role != "MANAGER" and selected_id != existing_author_id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "작성자는 본인 또는 관리자만 선택할 수 있습니다"
        )
    return author


@router.post("", response_model=KnowhowOut, status_code=status.HTTP_201_CREATED)
def create_knowhow(
    payload: KnowhowCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> KnowhowOut:
    author = _selected_author(db, who, payload.author_id)
    knowhow = Knowhow(
        author_id=author.user_id,
        title=payload.title,
        content=payload.content,
        conditions=payload.conditions,
        defect_codes=payload.defect_codes,
        source_language=author.language,
    )
    # 번역은 DB 쓰기 전에 — 공지와 같다
    knowhow.translations = _translations(knowhow, author.language)
    similar_cases.embed_knowhow(knowhow)
    db.add(knowhow)
    db.commit()
    db.refresh(knowhow)
    return _to_out(knowhow, author.name)


@router.get("", response_model=list[KnowhowOut])
def list_knowhow(
    db: DbDep,
    _who: Annotated[CurrentUser, Depends(current_user)],
    defect_code: str | None = None,
) -> list[KnowhowOut]:
    stmt = (
        select(Knowhow, AppUser.name)
        .join(AppUser, AppUser.user_id == Knowhow.author_id)
        .order_by(Knowhow.created_at.desc())
    )
    if defect_code is not None:
        stmt = stmt.where(Knowhow.defect_codes.overlap([defect_code]))
    rows = db.execute(stmt).all()
    photos = _photos_of(db, [k.knowhow_id for k, _ in rows])
    return [_to_out(k, name, photos.get(k.knowhow_id, [])) for k, name in rows]


@router.patch("/{knowhow_id}", response_model=KnowhowOut)
def update_knowhow(
    knowhow_id: int,
    payload: KnowhowUpdate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> KnowhowOut:
    knowhow = _editable(db, knowhow_id, who)
    author = _selected_author(db, who, payload.author_id, knowhow.author_id)
    before = (knowhow.source_language, _texts(knowhow), knowhow.translations or {})
    knowhow.author_id = author.user_id
    knowhow.title = payload.title
    knowhow.content = payload.content
    knowhow.conditions = payload.conditions
    knowhow.defect_codes = payload.defect_codes
    # 원문 언어는 선택된 작성자 계정 기준을 유지한다 (API_REQUESTS.md 12절).
    knowhow.source_language = author.language
    knowhow.translations = _kept(_translations(knowhow, knowhow.source_language), knowhow, before)
    similar_cases.embed_knowhow(knowhow)
    db.commit()
    db.refresh(knowhow)
    photos = _photos_of(db, [knowhow.knowhow_id]).get(knowhow.knowhow_id, [])
    return _to_out(knowhow, author.name, photos)


@router.delete("/{knowhow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowhow(
    knowhow_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Response:
    knowhow = _editable(db, knowhow_id, who)
    photos = _photos_of(db, [knowhow_id]).get(knowhow_id, [])
    db.delete(knowhow)  # knowhow_photo 행은 FK CASCADE 로 같이 지워진다
    db.commit()
    _remove_files(photos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── 직접 올린 사진 (11-06, 소민 요청 A3) ──────────────────────────────────────


@router.post(
    "/{knowhow_id}/photos", response_model=KnowhowPhotoOut, status_code=status.HTTP_201_CREATED
)
async def upload_photo(
    knowhow_id: int,
    file: UploadFile,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> KnowhowPhotoOut:
    """multipart `file` 1장. jpg·png · 5MB 이하 · 글당 5장. 올릴 수 있는 사람은 글을 고칠 수 있는 사람
    (본인 또는 관리자). 413 = 크기 초과 · 415 = jpg/png 아님 · 409 = 5장 다 참."""
    knowhow = _editable(db, knowhow_id, who)
    data = await file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "사진은 5MB 이하여야 합니다")
    kind = next((v for magic, v in PHOTO_TYPES.items() if data.startswith(magic)), None)
    if kind is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "jpg·png 만 올릴 수 있습니다")
    if len(_photos_of(db, [knowhow_id]).get(knowhow_id, [])) >= MAX_PHOTOS:
        raise HTTPException(status.HTTP_409_CONFLICT, f"사진은 글당 {MAX_PHOTOS}장까지입니다")
    content_type, ext = kind
    photo = KnowhowPhoto(
        knowhow_id=knowhow.knowhow_id,
        rel_path=f"{knowhow.knowhow_id}/{secrets.token_hex(8)}.{ext}",
        content_type=content_type,
        size_bytes=len(data),
    )
    path = _photo_path(photo)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return KnowhowPhotoOut(photo_id=photo.photo_id, url=_photo_url(photo))


@router.get("/{knowhow_id}/photos/{photo_id}")
def get_photo(
    knowhow_id: int,
    photo_id: int,
    db: DbDep,
    _who: Annotated[CurrentUser, Depends(current_user)],
) -> FileResponse:
    """사진 파일. 로그인만 있으면 누구나(글 읽기와 같다). 주소가 사진마다 고정이라 1년 캐시."""
    photo = db.get(KnowhowPhoto, photo_id)
    if photo is None or photo.knowhow_id != knowhow_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사진이 없습니다")
    path = _photo_path(photo)
    if _media_root() not in path.parents or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사진 파일이 없습니다")
    return FileResponse(
        path,
        media_type=photo.content_type,
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


@router.delete("/{knowhow_id}/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_photo(
    knowhow_id: int,
    photo_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Response:
    _editable(db, knowhow_id, who)
    photo = db.get(KnowhowPhoto, photo_id)
    if photo is None or photo.knowhow_id != knowhow_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사진이 없습니다")
    db.delete(photo)
    db.commit()
    _remove_files([photo])
    return Response(status_code=status.HTTP_204_NO_CONTENT)
