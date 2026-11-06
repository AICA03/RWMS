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

from concurrent.futures import ThreadPoolExecutor
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep, current_user
from app.db.models import AppUser, Knowhow
from app.schemas.knowhow import KnowhowCreate, KnowhowOut, KnowhowUpdate
from app.services import similar_cases, translate
from app.services.languages import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES

router = APIRouter(prefix="/api/knowhow", tags=["knowhow"])

# conditions 안에서 번역하는 글 칸. 나머지(source·material·thickness·current·voltage·gas·result·photos)는
# 작업 ID·숫자·코드값·사진이라 번역하지 않는다 (12절)
TRANSLATED_CONDITION_KEYS = ("situation", "judgment", "caution", "other")
# 글 1건 = 언어 5개 × 최대 6칸 = 30번 호출. 한꺼번에 다 띄우지 않고 이 수만큼만 동시에 부른다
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
            return lang, field, translate.translate(text, source, lang)
        except translate.TranslateError:
            return lang, field, None

    out: dict[str, dict[str, str]] = {lang: {} for lang in targets}
    if jobs:
        with ThreadPoolExecutor(max_workers=min(TRANSLATE_WORKERS, len(jobs))) as pool:
            for lang, field, result in pool.map(one, jobs):
                if result:
                    out[lang][field] = result
    return out


def _to_out(k: Knowhow, author_name: str) -> KnowhowOut:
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
    )


def _editable(db: DbDep, knowhow_id: int, who: CurrentUser) -> Knowhow:
    """있는 글이고, 본인 글이거나 관리자여야 한다. 404 → 403 순서로 본다."""
    knowhow = db.get(Knowhow, knowhow_id)
    if knowhow is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "현장 지식을 찾을 수 없습니다")
    if not who.principal.is_manager and knowhow.author_id != who.user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "본인 글만 고칠 수 있습니다")
    return knowhow


@router.post("", response_model=KnowhowOut, status_code=status.HTTP_201_CREATED)
def create_knowhow(
    payload: KnowhowCreate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> KnowhowOut:
    knowhow = Knowhow(
        author_id=who.user.user_id,
        title=payload.title,
        content=payload.content,
        conditions=payload.conditions,
        defect_codes=payload.defect_codes,
        source_language=who.user.language,
    )
    # 번역은 DB 쓰기 전에 — 공지와 같다
    knowhow.translations = _translations(knowhow, who.user.language)
    similar_cases.embed_knowhow(knowhow)
    db.add(knowhow)
    db.commit()
    db.refresh(knowhow)
    return _to_out(knowhow, who.user.name)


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
    return [_to_out(k, name) for k, name in db.execute(stmt).all()]


@router.patch("/{knowhow_id}", response_model=KnowhowOut)
def update_knowhow(
    knowhow_id: int,
    payload: KnowhowUpdate,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> KnowhowOut:
    knowhow = _editable(db, knowhow_id, who)
    author = db.get(AppUser, knowhow.author_id)
    knowhow.title = payload.title
    knowhow.content = payload.content
    knowhow.conditions = payload.conditions
    knowhow.defect_codes = payload.defect_codes
    # 관리자가 고쳐도 원문 언어는 작성자 계정 언어 그대로 — 글은 작성자 것이다 (12절)
    knowhow.source_language = author.language if author else DEFAULT_LANGUAGE
    knowhow.translations = _translations(knowhow, knowhow.source_language)
    similar_cases.embed_knowhow(knowhow)
    db.commit()
    db.refresh(knowhow)
    return _to_out(knowhow, author.name if author else "")


@router.delete("/{knowhow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowhow(
    knowhow_id: int,
    db: DbDep,
    who: Annotated[CurrentUser, Depends(current_user)],
) -> Response:
    knowhow = _editable(db, knowhow_id, who)
    db.delete(knowhow)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
