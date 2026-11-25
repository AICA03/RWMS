"""전체 공지 (10-28 · API_REQUESTS.md 8절). 관리자가 쓰고, 작업자 요약 팝업 맨 위·화면 위 띠에 보인다.

GET   /api/notices/current       게시 중인 공지. 로그인한 누구나. 없으면 204
GET   /api/notices               전체 목록(지난 공지 포함), 최신순. 로그인한 누구나
POST  /api/notices               관리자만. {content(1~500자), ends_at|null}. 201. 게시 중이던 공지는 내려간다
PATCH /api/notices/{id}/close    관리자만. 게시 중인 공지를 지금 내린다. 이미 내려갔으면 409

번역: 저장할 때 한국어(SOURCE_LANGUAGE)에서 나머지 지원 언어(en·id·th)로 외부
번역 API(services/translate.py, 메모 다국어와 같은 모듈·키)를 불러 `translations` 에 담는다.
원문 언어는 쓴 사람의 화면 언어를 따르지 않는다 — 관리자가 화면만 인도네시아어로 두고 한국어로 쓰면
인도네시아어 번역이 안 만들어져 그 언어 작업자가 원문만 봤다 (11-25 점검 1-4). 화면(NoticeText)도
원문을 한국어로 보고 그린다.
실패한 언어는 "" — 화면은 번역이 있으면 번역문을 크게·원문을 작게, 없으면 원문만 보인다.
`OPENAI_API_KEY` 가 없으면 전부 "" 이고 공지는 그대로 올라간다. 읽음 처리는 서버에 두지 않는다.
"""

from __future__ import annotations

import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import AppUser, Notice
from app.schemas.notices import NoticeCreate, NoticeOut
from app.services import translate
from app.services.languages import SUPPORTED_LANGUAGES

router = APIRouter(prefix="/api/notices", tags=["notices"])

SOURCE_LANGUAGE = "ko"  # 공지 원문 언어 — 모듈 설명 「번역」


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _is_active(n: Notice, now: dt.datetime) -> bool:
    return n.closed_at is None and (n.ends_at is None or n.ends_at > now)


def _require_manager(who: CurrentUser) -> None:
    if not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "전체 공지는 관리자만 쓸 수 있습니다")


def _to_out(n: Notice, names: dict[int, str]) -> NoticeOut:
    return NoticeOut(
        notice_id=n.notice_id,
        content=n.content,
        created_by=n.created_by,
        created_by_name=names.get(n.created_by, f"#{n.created_by}"),
        created_at=n.created_at,
        ends_at=n.ends_at,
        closed_at=n.closed_at,
        translations=dict(n.translations or {}),
    )


def _names(db: DbDep, rows: list[Notice]) -> dict[int, str]:
    ids = {n.created_by for n in rows}
    if not ids:
        return {}
    rows = db.execute(select(AppUser.user_id, AppUser.name).where(AppUser.user_id.in_(ids))).all()
    return dict(rows)


def _translations(content: str, source: str) -> dict[str, str]:
    """원문 언어를 뺀 지원 언어 전부. 실패(키 없음·API 오류)한 언어는 ""."""
    targets = [lang for lang in SUPPORTED_LANGUAGES if lang != source]

    def one(target: str) -> str:
        try:
            return translate.translate(content, source, target, kind="notice") or ""
        except translate.TranslateError:
            return ""

    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        results = list(pool.map(one, targets))
    return dict(zip(targets, results))


@router.get(
    "/current", response_model=NoticeOut, responses={204: {"description": "게시 중인 공지 없음"}}
)
def current_notice(db: DbDep, _who: Annotated[CurrentUser, Depends(current_user)]):
    now = _now()
    for n in db.scalars(
        select(Notice).where(Notice.closed_at.is_(None)).order_by(Notice.notice_id.desc())
    ):
        if _is_active(n, now):
            return _to_out(n, _names(db, [n]))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("", response_model=list[NoticeOut])
def list_notices(db: DbDep, _who: Annotated[CurrentUser, Depends(current_user)]) -> list[NoticeOut]:
    rows = list(db.scalars(select(Notice).order_by(Notice.notice_id.desc())))
    names = _names(db, rows)
    return [_to_out(n, names) for n in rows]


@router.post("", response_model=NoticeOut, status_code=status.HTTP_201_CREATED)
def create_notice(
    body: NoticeCreate, db: DbDep, who: Annotated[CurrentUser, Depends(current_user)]
) -> NoticeOut:
    _require_manager(who)
    now = _now()
    content = body.content.strip()
    if not content:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "공지는 1~500자로 적어 주세요")
    ends_at = body.ends_at
    if ends_at is not None:
        if ends_at.tzinfo is None:
            ends_at = ends_at.replace(tzinfo=dt.timezone.utc)
        if ends_at <= now:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "게시 종료 시각은 지금 이후여야 합니다"
            )
    # 번역은 DB 쓰기 전에 — 번역이 느려도 "게시 중 하나" 규칙은 한 트랜잭션에서 지킨다
    translations = _translations(content, SOURCE_LANGUAGE)
    for n in db.scalars(select(Notice).where(Notice.closed_at.is_(None))):
        if _is_active(n, now):
            n.closed_at = now
    notice = Notice(
        content=content,
        source_language=SOURCE_LANGUAGE,
        translations=translations,
        created_by=who.user.user_id,
        ends_at=ends_at,
    )
    db.add(notice)
    db.commit()
    db.refresh(notice)
    return _to_out(notice, {who.user.user_id: who.user.name})


@router.patch("/{notice_id}/close", response_model=NoticeOut)
def close_notice(
    notice_id: int, db: DbDep, who: Annotated[CurrentUser, Depends(current_user)]
) -> NoticeOut:
    _require_manager(who)
    n = db.get(Notice, notice_id)
    if n is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "공지를 찾을 수 없습니다")
    now = _now()
    if not _is_active(n, now):
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 내려간 공지입니다")
    n.closed_at = now
    db.commit()
    db.refresh(n)
    return _to_out(n, _names(db, [n]))
