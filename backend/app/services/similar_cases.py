"""유사 사례·과거 조치 검색 (FR-09 · 설계서 3.7 · 11-03).

판정 1건을 받아 ① 비슷한 현장 지식 ② 같은 결함을 겪은 다른 판정의 조치 기록을 돌려준다.
LLM 은 쓰지 않는다 — 검색은 결정적이고, 인수인계·보고서(report_agent)도 이 함수로 근거를 모은다.

현장 지식 검색 순서(설계서 "1차 필터 후 2차 벡터"):
  1. `defect_codes` 가 겹치는 글을 임베딩 코사인 유사도 순으로
  2. 모자라면 코드가 안 겹치는 글에서 유사도 순으로 채움
  임베딩 모델이 없으면(embeddings.available() False) 코드 겹침 + 최신순, 유사도는 None.
과거 조치: 같은 결함 코드(기준 초과)를 가진 다른 판정의 조치 기록, 최신순. 재검사 결과가
정상·부분 개선이면 "효과 있음". 공정 범위를 걸지 않는다 — 다른 공정의 경험을 보라고 있는 기능이다
(B-9 "유사 사례의 세부 권한" 은 미정 — 결정되면 여기 한 곳만 바꾼다).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ActionRecord, AppUser, Inspection, InspectionDefect, Knowhow
from app.services import embeddings, memo_translation
from app.services.ml_bridge import DEFECT_NAMES

# 화면 표기 — 결함 코드 → 한글 (최종 HTML 의 결함 이름). 검색어와 보고서 문장이 같이 쓴다
DEFECT_KO = {
    "C01": "기공",
    "C02": "스패터",
    "C03": "언더컷",
    "C04": "오버랩",
    "C05": "과볼록",
    "C06": "과용입",
    "C07": "융합 불량",
    "C08": "용락",
    "C09": "크레이터 균열",
    "C10": "작업 누락",
    "C11": "편용접",
}
# 재검사 결과 중 "조치가 들었다"로 보는 값 (ActionCreate.result_status)
EFFECTIVE_RESULTS = frozenset({"NORMAL", "PARTIAL_IMPROVED"})
KNOWHOW_TEXT_KEYS = ("situation", "judgment", "caution", "other")


def defect_name(code: str) -> str:
    return DEFECT_KO.get(code, DEFECT_NAMES.get(code, code))


def knowhow_text(k: Knowhow) -> str:
    """임베딩에 넣는 글 — 제목·본문·조건 글칸·결함 이름. 작업 ID·숫자·사진은 뺀다."""
    cond = k.conditions or {}
    parts = [k.title, k.content]
    parts += [cond.get(key) for key in KNOWHOW_TEXT_KEYS]
    parts += [defect_name(c) for c in (k.defect_codes or [])]
    return "\n".join(p.strip() for p in parts if isinstance(p, str) and p.strip())


def embed_knowhow(k: Knowhow) -> None:
    """등록·수정 때 임베딩을 채운다. 모델이 없으면 비워 둔다(검색은 코드 필터로 돈다)."""
    k.embedding = embeddings.embed_passage(knowhow_text(k))


def memo_text(content: str) -> str:
    """`[판정:결함] 메모` 에서 표시를 떼고 글만."""
    return " ".join(
        piece.strip()
        for piece in memo_translation.MARKER.split(content)
        if piece.strip() and not memo_translation.MARKER.fullmatch(piece)
    )


@dataclass
class KnowhowHit:
    knowhow: Knowhow
    author_name: str
    similarity: float | None  # 코사인 유사도 0~1. 모델이 없으면 None


@dataclass
class ActionHit:
    action: ActionRecord
    content: str  # 보는 사람 언어
    content_language: str | None
    defect_codes: list[str]

    @property
    def effective(self) -> bool:
        return self.action.result_status in EFFECTIVE_RESULTS


def find_knowhow(
    db: Session, query_text: str, defect_codes: list[str], limit: int = 3
) -> list[KnowhowHit]:
    """코드가 겹치는 글 → 유사도 순, 모자라면 나머지 글 → 유사도 순."""
    if not defect_codes and not query_text.strip():
        return []
    vec = embeddings.embed_query(query_text) if query_text.strip() else None
    hits: list[KnowhowHit] = []
    picked: set[int] = set()

    def take(with_codes: bool) -> None:
        if len(hits) >= limit:
            return
        stmt = select(Knowhow, AppUser.name).join(AppUser, AppUser.user_id == Knowhow.author_id)
        if with_codes:
            if not defect_codes:
                return
            stmt = stmt.where(Knowhow.defect_codes.overlap(defect_codes))
        if picked:
            stmt = stmt.where(Knowhow.knowhow_id.not_in(picked))
        if vec is not None:
            distance = Knowhow.embedding.cosine_distance(vec)
            rows = db.execute(
                stmt.add_columns(distance)
                .where(Knowhow.embedding.is_not(None))
                .order_by(distance)
                .limit(limit - len(hits))
            ).all()
            for k, name, dist in rows:
                hits.append(KnowhowHit(k, name, round(max(0.0, 1.0 - float(dist)), 4)))
                picked.add(k.knowhow_id)
        else:
            rows = db.execute(
                stmt.order_by(Knowhow.created_at.desc()).limit(limit - len(hits))
            ).all()
            for k, name in rows:
                hits.append(KnowhowHit(k, name, None))
                picked.add(k.knowhow_id)

    take(with_codes=True)
    take(with_codes=False)
    return hits


def past_actions(
    db: Session,
    defect_codes: list[str],
    language: str,
    *,
    exclude_inspection_id: int | None = None,
    limit: int = 3,
) -> list[ActionHit]:
    """같은 결함(기준 초과)을 가진 다른 판정의 조치 기록, 최신순."""
    if not defect_codes:
        return []
    matched = (
        select(InspectionDefect.inspection_id)
        .where(
            InspectionDefect.defect_code.in_(defect_codes),
            InspectionDefect.is_over_threshold.is_(True),
        )
        .distinct()
    )
    stmt = (
        select(ActionRecord)
        .join(Inspection, Inspection.inspection_id == ActionRecord.inspection_id)
        .where(ActionRecord.inspection_id.in_(matched))
        .order_by(ActionRecord.performed_at.desc())
        .limit(limit)
    )
    if exclude_inspection_id is not None:
        stmt = stmt.where(ActionRecord.inspection_id != exclude_inspection_id)
    actions = list(db.scalars(stmt))
    if not actions:
        return []
    codes_of: dict[int, list[str]] = {}
    for iid, code in db.execute(
        select(InspectionDefect.inspection_id, InspectionDefect.defect_code)
        .where(
            InspectionDefect.inspection_id.in_({a.inspection_id for a in actions}),
            InspectionDefect.is_over_threshold.is_(True),
        )
        .order_by(InspectionDefect.defect_code)
    ):
        codes_of.setdefault(iid, []).append(code)
    shown = memo_translation.localize(db, actions, language)
    return [
        ActionHit(
            a, shown[a.action_id][0], shown[a.action_id][1], codes_of.get(a.inspection_id, [])
        )
        for a in actions
    ]


def query_text_for(defect_codes: list[str], latest_memo: str | None) -> str:
    """검색어 — 결함 이름 + 이번 판정의 최근 메모(표시 제거)."""
    parts = [defect_name(c) for c in defect_codes]
    if latest_memo:
        parts.append(memo_text(latest_memo))
    return " ".join(p for p in parts if p)


def recommendation_of(knowhow: list[KnowhowHit], actions: list[ActionHit]) -> str | None:
    """추천 조치 후보 — 가장 가까운 현장 지식의 실제 조치, 없으면 효과 있었던 최근 조치. LLM 없음."""
    if knowhow:
        return knowhow[0].knowhow.content
    for hit in actions:
        text = memo_text(hit.content)
        if hit.effective and text:  # 「(메모 없음)」만 있는 판정 기록은 추천이 못 된다
            return text
    return None
