"""DB 연결과 스키마 생성.

마이그레이션 도구를 쓰지 않는다 (설계서 7장). 시연 전까지 지켜야 할 운영
데이터가 없어 스키마를 다시 만들고 시드를 재적재하면 된다.
"""

from __future__ import annotations

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

import app.env  # noqa: F401 — .env 를 먼저 올린다
from app.db.models import Base
from app.env import env

# localhost 를 쓰지 않는다. WSL2 미러 네트워킹에서 ::1 이 응답하지 않아
# psycopg 가 IPv6 를 먼저 시도하다 16초씩 지연된다. 127.0.0.1 은 0.02초다.
DEFAULT_URL = "postgresql+psycopg://fp:fp@127.0.0.1:5432/fp"


def database_url() -> str:
    """DATABASE_URL이 비어 있으면 docker-compose 기본값을 쓴다."""
    return env("DATABASE_URL", DEFAULT_URL)


# 연결 풀 90 (SQLAlchemy 기본은 15). PostgreSQL max_connections 는 100 — 나머지는 psql·스크립트 몫.
# 요청은 연결을 쥔 채 다음 단계의 스레드(40개)를 기다린다. 풀이 작으면 스레드 40개가 전부 연결을 기다리며
# 멈춰 30초씩 서로 묶인다 — 11-11 부하 시험(100명 동시 로그인 실패), 11-12 시연 서버(작업 목록 화면이
# 판정 상세를 한 번에 80여 건 불러 사이트 전체가 멈춤). 풀보다 많은 요청은 main.py 의 ApiGate 가 줄 세운다
# 프로세스를 여러 개 띄울 때는 DB_POOL_MAX 로 프로세스당 수를 줄인다 (11-17, deploy/docker-compose.yml 의 api) —
# 프로세스 수 × 풀 이 PostgreSQL max_connections 를 넘으면 안 된다
POOL_MAX = int(env("DB_POOL_MAX", "90"))
_POOL_SIZE = min(30, POOL_MAX)
engine = create_engine(
    database_url(), future=True, pool_size=_POOL_SIZE, max_overflow=POOL_MAX - _POOL_SIZE
)
SessionLocal = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)


def create_all(drop: bool = False) -> None:
    """확장을 켜고 테이블을 만든다.

    drop=True면 먼저 전부 지운다. 운영 데이터가 생기기 전까지만 쓴다.
    """
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    if drop:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
