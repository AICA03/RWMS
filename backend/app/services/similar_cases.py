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

from sqlalchemy import nullslast, select
from sqlalchemy.orm import Session

from app.db.access import Principal, scope_inspections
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
    db: Session, query_text: str, defect_codes: list[str], limit: int = 3, *, fill: bool = True
) -> list[KnowhowHit]:
    """코드가 겹치는 글 → 유사도 순. `fill` 이면 모자랄 때 나머지 글 → 유사도 순으로 채운다.

    화면의 「유사 사례 Top 3」는 채우고(코드가 보이므로 사용자가 구분한다), 인수인계 주의사항·보고서
    재발방지처럼 "관련 지식"으로 쓰는 곳은 `fill=False` — 다른 결함의 글이 1위가 되면 안 된다 (성우 리뷰 5).
    임베딩이 비어 있는 글(모델 없을 때 등록된 것)도 코드가 맞으면 뒤에 붙는다(유사도 None, 성우 리뷰 6a).
    """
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
                .order_by(nullslast(distance), Knowhow.created_at.desc())
                .limit(limit - len(hits))
            ).all()
            for k, name, dist in rows:
                sim = None if dist is None else round(max(0.0, 1.0 - float(dist)), 4)
                hits.append(KnowhowHit(k, name, sim))
                picked.add(k.knowhow_id)
        else:
            rows = db.execute(
                stmt.order_by(Knowhow.created_at.desc()).limit(limit - len(hits))
            ).all()
            for k, name in rows:
                hits.append(KnowhowHit(k, name, None))
                picked.add(k.knowhow_id)

    take(with_codes=True)
    if fill:
        take(with_codes=False)
    return hits


def localized(k: Knowhow, field: str, language: str | None) -> str | None:
    """보는 사람 언어의 번역이 있으면 그것, 없으면 원문 (title · content · caution)."""
    tr = ((k.translations or {}).get(language) or {}) if language else {}
    if field == "caution":
        return tr.get("caution") or (k.conditions or {}).get("caution")
    return tr.get(field) or getattr(k, field)


def past_actions(
    db: Session,
    defect_codes: list[str],
    language: str,
    principal: Principal,
    *,
    exclude_inspection_id: int | None = None,
    limit: int = 3,
) -> list[ActionHit]:
    """같은 결함(기준 초과)을 가진 다른 판정의 **마지막** 조치 기록, 판정 하나에 한 건씩 최신순
    (한 판정의 조치 여러 건이 Top 3 를 다 차지하지 않게 — 성우 리뷰 10).

    범위는 판정 조회와 같다 — 작업자는 담당 공정의 조치만, 관리자는 전부 (11-10 결정 A: 조치 메모는
    다른 공정의 상세 기록이라 NFR-13·US-17 로 막는다. 공유 현장 지식은 `find_knowhow` 가 전 공정에서 찾는다).
    """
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
    latest = (
        select(ActionRecord.action_id)
        .distinct(ActionRecord.inspection_id)
        .where(ActionRecord.inspection_id.in_(matched))
        .order_by(
            ActionRecord.inspection_id,
            ActionRecord.performed_at.desc(),
            ActionRecord.action_id.desc(),
        )
    )
    if exclude_inspection_id is not None:
        latest = latest.where(ActionRecord.inspection_id != exclude_inspection_id)
    stmt = scope_inspections(
        select(ActionRecord)
        .join(Inspection, Inspection.inspection_id == ActionRecord.inspection_id)
        .where(ActionRecord.action_id.in_(latest))
        .order_by(ActionRecord.performed_at.desc())
        .limit(limit),
        principal,
    )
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


def recommendation_of(
    knowhow: list[KnowhowHit],
    actions: list[ActionHit],
    defect_codes: list[str] | None = None,
    language: str | None = None,
) -> str | None:
    """추천 조치 후보 — 결함 코드가 겹치는 가장 가까운 현장 지식의 실제 조치(보는 사람 언어), 없으면
    효과 있었던 최근 조치. 다른 결함의 글로 채운 자리는 추천하지 않는다 (성우 리뷰 5·7). LLM 없음."""
    for hit in knowhow:
        codes = set(hit.knowhow.defect_codes or [])
        if defect_codes is None or codes & set(defect_codes):
            return localized(hit.knowhow, "content", language)
    for hit in actions:
        text = memo_text(hit.content)
        if hit.effective and text:  # 「(메모 없음)」만 있는 판정 기록은 추천이 못 된다
            return text
    return None
