"""현장 지식 임베딩 따라잡기 — 11-03 이전 글(embedding 비어 있음)을 채운다.

    python scripts/embed_knowhow.py          # 비어 있는 글만
    python scripts/embed_knowhow.py --all    # 전부 다시 (임베딩 모델을 바꿨을 때)

새 글은 등록·수정 때 바로 채워지므로(app/api/knowhow.py) 보통은 한 번만 돌린다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.models import Knowhow  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.services import embeddings, similar_cases  # noqa: E402


def embed_missing(refresh_all: bool = False) -> int:
    """채운 글 수. 모델이 없으면 0."""
    if not embeddings.available():
        print("임베딩 모델을 못 읽었다 — 아무것도 바꾸지 않음", file=sys.stderr)
        return 0
    done = 0
    with SessionLocal() as s:
        stmt = select(Knowhow)
        if not refresh_all:
            stmt = stmt.where(Knowhow.embedding.is_(None))
        for k in s.scalars(stmt):
            similar_cases.embed_knowhow(k)
            done += 1
        s.commit()
    return done


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--all", action="store_true", help="이미 있는 임베딩도 다시 만든다")
    args = parser.parse_args()
    print(f"임베딩 {embed_missing(args.all)}건")
