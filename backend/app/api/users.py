"""근무자 관리 (S-11 · FR-26). 관리자만.

GET   /api/processes           공정 목록 (A1~B3). 담당 편집 화면의 선택지
GET   /api/users               등록 근무자와 담당 공정
PATCH /api/users/{user_id}     담당 공정 편집

계정 발급·비밀번호 초기화·사용 중지는 범위 밖이다 (REQUIREMENTS_v2 A-5 후순위).
담당을 바꿔도 그 사람의 **살아 있는 세션에는 반영되지 않는다** — 세션이 로그인
시점 담당을 들고 있다 (설계서 3.11). 재로그인해야 한다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import AppUser, Process
from app.schemas.users import ProcessOut, UserOut, UserUpdate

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
        created_at=u.created_at,
    )


@router.get("/api/processes", response_model=list[ProcessOut])
def list_processes(db: DbDep, _who: Annotated[CurrentUser, Depends(current_user)]) -> list[Process]:
    return list(db.scalars(select(Process).order_by(Process.line_code, Process.process_no)))


@router.get("/api/users", response_model=list[UserOut])
def list_users(db: DbDep, who: Annotated[CurrentUser, Depends(current_user)]) -> list[UserOut]:
    _require_manager(who)
    return [_to_out(u) for u in db.scalars(select(AppUser).order_by(AppUser.login_id))]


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

    # 배열이라 FK 가 없다. 원소가 실제 공정인지 여기서 검증한다 (설계서 7장)
    wanted = sorted(set(body.process_ids))
    known = set(db.scalars(select(Process.process_id).where(Process.process_id.in_(wanted))))
    unknown = [p for p in wanted if p not in known]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"없는 공정입니다: {unknown}")

    user.process_ids = wanted
    db.commit()
    db.refresh(user)
    return _to_out(user)
