"""근무자 관리 (S-11 · FR-26). 관리자만.

GET   /api/processes           공정 목록 (A1~B3). 담당 편집 화면의 선택지
GET   /api/users               등록 근무자와 담당 공정
GET   /api/users/names         이름 목록 — 로그인한 누구나 (10-21, 사람 ID 를 이름으로 보이기 위해)
POST  /api/users               작업자 계정 발급 (10-13 — 근무자 관리 화면의 계정 추가)
PATCH /api/users/{user_id}     담당 공정 · 언어 · 허용 언어 편집
PATCH /api/users/me            본인 화면 언어 (10-28 · API_REQUESTS.md 7절) — 로그인한 누구나
POST  /api/users/me/password   본인 비밀번호 변경 (10-28 · 9절) — 204, 현재 비밀번호 틀리면 400

언어는 허용 언어(allowed_languages) 안에서만 고를 수 있다 — 아니면 422 (10절).
비밀번호 초기화·사용 중지는 범위 밖이다 (REQUIREMENTS_v2 A-5 후순위).
담당을 바꿔도 그 사람의 **살아 있는 세션에는 반영되지 않는다** — 세션이 로그인
시점 담당을 들고 있다 (설계서 3.11). 재로그인해야 한다.
"""

from __future__ import annotations

import re
from typing import Annotated

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import AppUser, Process
from app.schemas.users import (
    LANGUAGE_PATTERN,
    MeUpdate,
    PasswordChange,
    ProcessOut,
    UserCreate,
    UserNameOut,
    UserOut,
    UserUpdate,
)
from app.services.languages import allowed_languages_of

router = APIRouter(tags=["users"])


def _require_manager(who: CurrentUser) -> None:
    if not who.principal.is_manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "근무자 관리는 관리자만 할 수 있습니다")


def _to_out(u: AppUser) -> UserOut:
    return UserOut(
        user_id=u.user_id,
        login_id=u.login_id,
        name=u.name,
        org=u.org,
        role=u.role,
        process_ids=list(u.process_ids or []),
        language=u.language,
        allowed_languages=allowed_languages_of(u.role, u.allowed_languages),
        created_at=u.created_at,
    )


def _checked_languages(allowed: list[str], language: str) -> list[str]:
    """허용 언어 목록을 검증한다 — 지원 코드만, 기본 언어가 그 안에 있어야 한다."""
    bad = [lang for lang in allowed if not re.fullmatch(LANGUAGE_PATTERN, lang)]
    if bad:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"지원하지 않는 언어입니다: {bad}"
        )
    wanted = list(dict.fromkeys(allowed))
    if language not in wanted:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"언어 {language} 가 허용 언어에 없습니다"
        )
    return wanted


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


@router.get("/api/processes", response_model=list[ProcessOut])
def list_processes(db: DbDep, _who: Annotated[CurrentUser, Depends(current_user)]) -> list[Process]:
    return list(db.scalars(select(Process).order_by(Process.process_id)))


@router.get("/api/users", response_model=list[UserOut])
def list_users(db: DbDep, who: Annotated[CurrentUser, Depends(current_user)]) -> list[UserOut]:
    _require_manager(who)
    return [_to_out(u) for u in db.scalars(select(AppUser).order_by(AppUser.login_id))]


@router.get("/api/users/names", response_model=list[UserNameOut])
def list_user_names(
    db: DbDep, _who: Annotated[CurrentUser, Depends(current_user)]
) -> list[UserNameOut]:
    """이름 목록. 관리자 전용인 /api/users 와 달리 누구나 — 비밀번호·담당은 싣지 않는다."""
    return [
        UserNameOut(user_id=u.user_id, login_id=u.login_id, name=u.name, role=u.role)
        for u in db.scalars(select(AppUser).order_by(AppUser.login_id))
    ]


@router.patch("/api/users/me", response_model=UserOut)
def update_me(
    body: MeUpdate, db: DbDep, who: Annotated[CurrentUser, Depends(current_user)]
) -> UserOut:
    """본인 화면 언어. 허용 언어 밖이면 422 — 관리자는 4종 전부 허용(11-02). 살아 있는 세션에 바로 반영된다
    (언어는 세션에 안 싣는다)."""
    user = db.get(AppUser, who.user.user_id)
    _checked_languages(allowed_languages_of(user.role, user.allowed_languages), body.language)
    user.language = body.language
    db.commit()
    db.refresh(user)
    return _to_out(user)


@router.post("/api/users/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_my_password(
    body: PasswordChange, db: DbDep, who: Annotated[CurrentUser, Depends(current_user)]
) -> Response:
    """본인 비밀번호 변경. 현재 비밀번호가 틀리면 400. 다른 기기 세션은 그대로 둔다."""
    user = db.get(AppUser, who.user.user_id)
    if not bcrypt.checkpw(
        body.current_password.encode("utf-8"), user.password_hash.encode("ascii")
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "현재 비밀번호가 맞지 않습니다")
    user.password_hash = _hash(body.new_password)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _checked_process_ids(db: DbDep, process_ids: list[int], role: str = "WORKER") -> list[int]:
    """배열이라 FK 가 없다. 원소가 실제 공정인지 여기서 검증한다 (설계서 7장).
    작업자는 정확히 하나(RH 또는 LH), 관리자는 빈 배열(전체) — 11-10 소민 14절 R4."""
    wanted = sorted(set(process_ids))
    if role == "WORKER" and len(wanted) != 1:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "작업자는 담당 공정(RH 또는 LH)을 하나만 가집니다"
        )
    if role != "WORKER" and wanted:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "관리자는 담당 공정이 없습니다(전체)"
        )
    known = set(db.scalars(select(Process.process_id).where(Process.process_id.in_(wanted))))
    unknown = [p for p in wanted if p not in known]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"없는 공정입니다: {unknown}")
    return wanted


@router.post("/api/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> UserOut:
    """작업자 계정 발급 (10-13). 관리자만. 사번이 겹치면 409."""
    _require_manager(who)
    if db.scalar(select(AppUser.user_id).where(AppUser.login_id == body.login_id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 등록된 사번입니다")
    user = AppUser(
        login_id=body.login_id,
        password_hash=_hash(body.password),
        name=body.name.strip(),
        role="WORKER",
        process_ids=_checked_process_ids(db, body.process_ids),
        language=body.language,
        allowed_languages=_checked_languages(
            body.allowed_languages or [body.language], body.language
        ),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _to_out(user)


@router.patch("/api/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    body: UserUpdate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> UserOut:
    _require_manager(who)
    user = db.get(AppUser, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "근무자를 찾을 수 없습니다")

    if body.process_ids is not None:
        user.process_ids = _checked_process_ids(db, body.process_ids, user.role)
    language = body.language if body.language is not None else user.language
    allowed = body.allowed_languages
    if allowed is None:
        allowed = list(user.allowed_languages or [])
    if body.language is not None or body.allowed_languages is not None:
        user.allowed_languages = _checked_languages(allowed, language)
        user.language = language
    db.commit()
    db.refresh(user)
    return _to_out(user)
