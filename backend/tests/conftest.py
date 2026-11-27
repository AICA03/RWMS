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

from app.db.models import (  # noqa: E402
    ActionRecord,
    AppUser,
    Inspection,
    InspectionDefect,
    Knowhow,
    Notice,
    Process,
    Report,
    Shift,
    SupervisorCall,
    Task,
    UserSession,
    WeldSample,
)
from app.db.session import SessionLocal  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(autouse=True)
def _stub_hold(monkeypatch):
    """개발자 .env 의 MODEL_STUB 값과 무관하게 테스트는 항상 더미 HOLD 기준이다."""
    from app.services import ml_bridge

    monkeypatch.setattr(ml_bridge, "MODEL_STUB", "hold")
    monkeypatch.setattr(ml_bridge, "MODEL_WEIGHTS", None)
    monkeypatch.setattr(ml_bridge, "_classifier", None)


@pytest.fixture(autouse=True)
def _fake_translate(monkeypatch):
    """조치 저장이 메모를 영어로 번역한다 (11-16 팀 회의). 테스트는 OpenAI 를 부르지 않는다 —
    `en:원문` 처럼 대상 언어 코드만 앞에 붙여 돌려준다. 번역 자체를 보는 테스트는 이걸 다시 덮어쓴다."""
    from app.services import translate

    monkeypatch.setattr(
        translate,
        "translate",
        lambda text, source, target, kind="memo": text if source == target else f"{target}:{text}",
    )


@pytest.fixture(autouse=True)
def _no_llm(monkeypatch):
    """보고서 초안은 LLM 없이(근거 목록만으로) 만든다. LLM 자체를 보는 테스트는 다시 덮어쓴다."""
    from app.services import llm

    monkeypatch.setattr(llm, "complete", lambda *a, **k: None)


def fake_embedding(text: str, dim: int = 768) -> list[float]:
    """글자 2개씩(bigram) 해시로 만든 결정적 벡터 — 같은 낱말을 쓴 글끼리 코사인 유사도가 높다.
    e5 모델(1.1GB)을 테스트마다 읽지 않으려는 대체물이고, 검색 순서를 보는 데만 쓴다."""
    import math
    import zlib

    body = text.split(": ", 1)[1] if text.startswith(("query: ", "passage: ")) else text
    vec = [0.0] * dim
    for i in range(len(body) - 1):
        vec[zlib.crc32(body[i : i + 2].encode()) % dim] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


@pytest.fixture(autouse=True)
def _fake_embeddings(monkeypatch):
    from app.services import embeddings

    # 접두어("query: "·"passage: ")를 붙이는 진짜 embed_* 는 그대로 두고 모델 호출만 바꾼다
    monkeypatch.setattr(embeddings, "_encode", fake_embedding)
    monkeypatch.setattr(embeddings, "available", lambda: True)


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture()
def worker():
    """담당 공정이 하나(RH)인 작업자 계정. 비밀번호는 무작위다."""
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
            process_ids=procs[:1],
        )
        s.add(user)
        s.commit()
        info = {
            "login_id": login_id,
            "password": password,
            "user_id": user.user_id,
            "process_ids": procs[:1],
        }
    yield info
    with SessionLocal() as s:
        s.execute(delete(UserSession).where(UserSession.user_id == info["user_id"]))
        s.execute(delete(AppUser).where(AppUser.user_id == info["user_id"]))
        s.commit()


@pytest.fixture()
def people(monkeypatch):
    """담당 작업자(RH) · 타공정 작업자(LH) · 관리자. 끝나면 만든 행 전부 삭제.

    `people["inspections"]` 에 테스트가 만든 판정 id 를 넣어 두면 같이 지운다.
    `people["sample_id"]` 는 Intel 샘플(side 없음)이라 판정 생성 때 `process_id` 를 그대로 쓴다.
    """
    from app import config

    # 통합 테스트의 판정 준비는 시연 환경의 관리자 API로 한다. 조회·조치 역할은 각 테스트가 정한다.
    monkeypatch.setattr(config, "DEMO_MODE", True)
    pw = secrets.token_urlsafe(9)
    pw_hash = bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()
    with SessionLocal() as s:
        procs = list(s.scalars(select(Process.process_id).order_by(Process.process_id)))
        assert len(procs) >= 2, "시드가 없다. scripts/seed.py 를 먼저 돌린다"
        users = {
            "worker": AppUser(
                login_id="ta_w_" + secrets.token_hex(3),
                password_hash=pw_hash,
                name="담당",
                role="WORKER",
                process_ids=[procs[0]],
            ),
            "other": AppUser(
                login_id="ta_o_" + secrets.token_hex(3),
                password_hash=pw_hash,
                name="타공정",
                role="WORKER",
                process_ids=[procs[1]],
            ),
            "manager": AppUser(
                login_id="ta_m_" + secrets.token_hex(3),
                password_hash=pw_hash,
                name="관리자",
                role="MANAGER",
                process_ids=[],
            ),
        }
        s.add_all(users.values())
        s.commit()
        sample_id = s.scalar(select(WeldSample.sample_id).order_by(WeldSample.sample_id).limit(1))
        ctx = {
            "pw": pw,
            "ids": {k: u.user_id for k, u in users.items()},
            "logins": {k: u.login_id for k, u in users.items()},
            "p_mine": procs[0],
            "p_other": procs[1],
            "sample_id": sample_id,
            "inspections": [],
            "reports": [],
        }
    yield ctx
    with SessionLocal() as s:
        uids = list(ctx["ids"].values())
        iids = ctx["inspections"]
        s.execute(
            delete(SupervisorCall).where(
                SupervisorCall.requested_by.in_(uids) | SupervisorCall.inspection_id.in_(iids)
            )
        )
        s.execute(delete(Shift).where(Shift.user_id.in_(uids)))
        s.execute(delete(Report).where(Report.report_id.in_(ctx["reports"])))
        s.execute(delete(Knowhow).where(Knowhow.author_id.in_(uids)))
        s.execute(delete(Notice).where(Notice.created_by.in_(uids)))
        s.execute(delete(ActionRecord).where(ActionRecord.inspection_id.in_(iids)))
        s.execute(delete(Task).where(Task.inspection_id.in_(iids)))
        s.execute(delete(InspectionDefect).where(InspectionDefect.inspection_id.in_(iids)))
        s.execute(delete(Inspection).where(Inspection.inspection_id.in_(iids)))
        s.execute(delete(UserSession).where(UserSession.user_id.in_(uids)))
        s.execute(delete(AppUser).where(AppUser.user_id.in_(uids)))
        s.commit()


def login_as(people, who: str) -> TestClient:
    c = TestClient(create_app())
    r = c.post(
        "/api/auth/login", json={"login_id": people["logins"][who], "password": people["pw"]}
    )
    assert r.status_code == 200, r.text
    return c
