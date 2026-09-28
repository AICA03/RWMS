"""인증 API 테스트 공통 준비.

로컬 PostgreSQL(`DATABASE_URL`)을 그대로 쓴다. smoke_test.py 와 같은 방식이다.
테스트 계정은 매번 만들고 끝나면 지운다. 시드 계정은 건드리지 않는다.
"""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.models import AppUser, Process, UserSession  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture()
def worker():
    """담당 공정이 두 개인 작업자 계정. 비밀번호는 무작위다."""
    login_id = "test_" + secrets.token_hex(4)
    password = secrets.token_urlsafe(9)
    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")
    with SessionLocal() as s:
        procs = list(s.scalars(select(Process.process_id).order_by(Process.process_id)))
        assert len(procs) >= 2, "시드가 없다. scripts/seed.py 를 먼저 돌린다"
        user = AppUser(
            login_id=login_id,
            password_hash=pw_hash,
            name="테스트 작업자",
            role="WORKER",
            process_ids=procs[:2],
        )
        s.add(user)
        s.commit()
        info = {
            "login_id": login_id,
            "password": password,
            "user_id": user.user_id,
            "process_ids": procs[:2],
        }
    yield info
    with SessionLocal() as s:
        s.execute(delete(UserSession).where(UserSession.user_id == info["user_id"]))
        s.execute(delete(AppUser).where(AppUser.user_id == info["user_id"]))
        s.commit()
