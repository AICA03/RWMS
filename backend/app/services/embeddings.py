"""문장 임베딩 — 현장 지식 검색(FR-09, 설계서 3.7)용. 모델은 로컬 `intfloat/multilingual-e5-base`(768차원).

API 키 없이 돈다. 첫 호출 때 모델을 읽어 들이고(처음 한 번 내려받음, 약 1.1GB) 프로세스 안에 둔다.
`sentence-transformers` 가 없거나 모델을 못 읽으면 None 을 돌려준다 — 부르는 쪽은 결함 코드 필터만으로
검색을 이어 간다(services/similar_cases.py). 테스트는 conftest 가 가짜 임베딩으로 바꾼다.

e5 는 질문과 문서에 접두어를 요구한다: 검색어는 "query: ", 저장 글은 "passage: ".
"""

from __future__ import annotations

import logging
import threading

from app.env import env

log = logging.getLogger(__name__)

EMBED_MODEL = env("EMBED_MODEL", "intfloat/multilingual-e5-base")
# 설계서 3.7 · models.EMBEDDING_DIM 과 같아야 한다. 모델을 바꾸면 컬럼 차원도 바꾼다
EMBEDDING_DIM = 768

_model = None
_failed = False
_lock = threading.Lock()


def _load():
    """모델을 한 번만 읽는다. 실패하면 이 프로세스에서는 다시 시도하지 않는다."""
    global _model, _failed
    if _model is not None or _failed:
        return _model
    with _lock:
        if _model is not None or _failed:
            return _model
        try:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(EMBED_MODEL, device="cpu")
        except Exception as exc:  # 패키지 없음·내려받기 실패·메모리 — 전부 "검색 없이 간다"
            log.warning("임베딩 모델을 못 읽어 벡터 검색 없이 간다 (%s): %s", EMBED_MODEL, exc)
            _failed = True
            return None
        _model = model
        return _model


def available() -> bool:
    return _load() is not None


def _encode(text: str) -> list[float] | None:
    model = _load()
    if model is None:
        return None
    vec = model.encode(text, normalize_embeddings=True)
    return [float(x) for x in vec]


def embed_query(text: str) -> list[float] | None:
    """검색어(판정의 결함 이름·메모) 임베딩."""
    return _encode("query: " + text)


def embed_passage(text: str) -> list[float] | None:
    """저장 글(현장 지식) 임베딩."""
    return _encode("passage: " + text)
