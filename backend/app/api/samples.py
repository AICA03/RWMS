"""샘플 조회(FR-01)와 근거 사진(FR-04).

weld_sample은 원본 데이터라 판정과 달리 공정 스코핑이 없다 — 로그인 여부만 확인한다.

사진은 DB 에 없고 `WELD_DATA_ROOT`(Intel) 또는 `FIELD_DATA_ROOT`(현장, `field/…`) 아래 파일이다
(설계서 설계 원칙 "경로만 저장", `app.config.media_file`).
`GET /api/samples/{sample_id}/images/{n}` 이 그 파일을 그대로 돌려준다. 화면은
`<img src>` 에 이 주소를 넣으면 된다.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.config import FIELD_PREFIX, media_file
from app.db.models import WeldSample
from app.schemas.samples import SampleOut
from app.services import ml_bridge

router = APIRouter(prefix="/api/samples", tags=["samples"])


def image_urls(sample: WeldSample) -> list[str]:
    """샘플의 사진 주소 목록. 순서가 촬영 각도 순번이다 (설계서 3.1)."""
    return [
        f"/api/samples/{sample.sample_id}/images/{i}" for i in range(len(sample.image_paths or []))
    ]


def _to_out(sample: WeldSample) -> SampleOut:
    return SampleOut(
        sample_id=sample.sample_id,
        batch_id=sample.batch_id,
        category=sample.category,
        image_paths=sample.image_paths,
        image_urls=image_urls(sample),
        audio_path=sample.audio_path,
        sensor_path=sample.sensor_path,
    )


@router.get("", response_model=list[SampleOut])
def list_samples(
    db: DbDep,
    _who: Annotated[CurrentUser, Depends(current_user)],
    limit: int = 50,
    offset: int = 0,
) -> list[SampleOut]:
    # 현재 모델 계열의 샘플만 (10-30). 스트림 풀과 같은 기준이고, 프론트는 첫 항목의 `field/` 접두사로
    # 어느 시연 목록을 쓸지 고른다 — Intel ID 가 정렬상 앞서므로 거르지 않으면 현장 체인에서도 Intel 로 보인다.
    is_field = WeldSample.sample_id.like(FIELD_PREFIX + "%")
    stmt = (
        select(WeldSample)
        .where(is_field if ml_bridge.MODEL_CHAIN == "field" else ~is_field)
        .order_by(WeldSample.sample_id)
        .offset(offset)
        .limit(min(limit, 200))
    )
    return [_to_out(s) for s in db.scalars(stmt)]


@router.get("/{sample_id:path}/images/{n}")
def get_image(
    sample_id: str,
    n: int,
    db: DbDep,
    _who: Annotated[CurrentUser, Depends(current_user)],
) -> FileResponse:
    """n 번째 사진 파일. sample_id 에 '/' 가 들어 있어 `:path` 로 받는다."""
    sample = db.get(WeldSample, sample_id)
    if sample is None or not sample.image_paths or not 0 <= n < len(sample.image_paths):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사진이 없습니다")
    found = media_file(sample.image_paths[n])
    if found is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "WELD_DATA_ROOT(또는 FIELD_DATA_ROOT) 가 설정되지 않았습니다"
        )
    root, path = found
    # DB 값이라 조작 여지는 적지만, 원본 폴더 밖은 어떤 경우에도 내보내지 않는다
    if root not in path.parents or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "사진 파일이 없습니다")
    return FileResponse(path, media_type="image/jpeg")
