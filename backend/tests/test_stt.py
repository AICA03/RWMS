"""음성 메모 전사(STT, frontend/API_REQUESTS.md 6절) — OpenAI는 실제로 부르지 않고 httpx.post를
가짜로 바꿔 검사한다.

신성우 공유본(stt_mvp_share/backend/tests/test_stt.py)을 이 저장소의 conftest(people·login_as)와
`/api/stt` 경로에 맞춰 옮겼다 (10-21). 데모 페이지 테스트는 페이지를 옮기지 않아 뺐다.
"""

from __future__ import annotations

import httpx
import pytest
from conftest import login_as
from sqlalchemy import update

from app.api import stt as stt_api
from app.db.models import AppUser
from app.db.session import SessionLocal
from app.services import stt

PATH = "/api/stt/transcribe"
AUDIO = ("audio", ("memo.webm", b"fake-opus-bytes", "audio/webm"))


class FakeResponse:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload


@pytest.fixture
def fake_openai(monkeypatch):
    """키를 넣고, OpenAI 호출을 가로채 요청 내용을 기록한다."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    calls = []

    def fake_post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        return FakeResponse(200, {"text": " 기공 발생, 가스 유량 확인함 "})

    monkeypatch.setattr(stt.httpx, "post", fake_post)
    return calls


def test_requires_login(client, fake_openai):
    res = client.post(PATH, files=[AUDIO])
    assert res.status_code == 401
    assert fake_openai == []


def test_transcribe_returns_text(people, fake_openai):
    res = login_as(people, "worker").post(PATH, files=[AUDIO])

    assert res.status_code == 200
    assert res.json() == {
        "text": "기공 발생, 가스 유량 확인함",
        "model": stt.STT_MODEL,
        "language": "ko",
    }
    sent = fake_openai[0]
    assert sent["url"] == stt.OPENAI_TRANSCRIBE_URL
    assert sent["data"]["model"] == stt.STT_MODEL
    assert sent["data"]["languages[]"] == ["ko"]  # 계정 언어 (gpt-transcribe 형식, 10-30)
    assert "keywords[]" not in sent["data"]  # 한국어 용어 힌트는 없음
    assert sent["headers"]["Authorization"] == "Bearer sk-test"


def test_transcribe_uses_account_language(people, fake_openai):
    with SessionLocal() as s:
        s.execute(
            update(AppUser).where(AppUser.user_id == people["ids"]["worker"]).values(language="th")
        )
        s.commit()

    res = login_as(people, "worker").post(PATH, files=[AUDIO])

    assert res.json()["language"] == "th"
    assert fake_openai[0]["data"]["languages[]"] == ["th"]


def test_term_hint_is_sent_only_for_its_language(people, fake_openai, monkeypatch):
    monkeypatch.setattr(stt, "TERM_HINTS", {"th": "ข้อบกพร่อง, ปกติ"})

    login_as(people, "worker").post(PATH, files=[AUDIO])  # 한국어 계정

    assert "keywords[]" not in fake_openai[0]["data"]  # 다른 언어 힌트를 붙이지 않는다
    assert stt._prompt_for("th") == "ข้อบกพร่อง, ปกติ"


@pytest.mark.parametrize("language", ["id", "th"])
def test_term_hint_is_sent_as_keywords(people, fake_openai, language):
    """gpt-transcribe는 힌트를 keywords[](단어마다 한 칸)로 받는다 (10-30)."""
    with SessionLocal() as s:
        s.execute(
            update(AppUser)
            .where(AppUser.user_id == people["ids"]["worker"])
            .values(language=language)
        )
        s.commit()

    login_as(people, "worker").post(PATH, files=[AUDIO])

    sent = fake_openai[0]["data"]
    assert sent["languages[]"] == [language]
    assert sent["keywords[]"] == stt.TERM_HINTS[language].split(", ")
    assert "prompt" not in sent and "language" not in sent


def test_older_model_gets_language_and_prompt(monkeypatch, fake_openai):
    """STT_MODEL을 이전 모델로 되돌려도 language·prompt 이름으로 보낸다."""
    monkeypatch.setattr(stt, "STT_MODEL", "gpt-4o-mini-transcribe")

    stt.transcribe(b"x", "memo.webm", "audio/webm", language="id")

    sent = fake_openai[0]["data"]
    assert sent["language"] == "id"
    assert sent["prompt"] == stt.TERM_HINTS["id"]
    assert "languages[]" not in sent and "keywords[]" not in sent


def test_blank_stt_model_falls_back_to_default(monkeypatch):
    """배포 .env 의 `STT_MODEL=`(빈 값)은 "안 정함"이다 — 빈 모델명을 보내면 OpenAI 가 400 을 준다(11-12 서버)."""
    import importlib

    monkeypatch.setenv("STT_MODEL", "")
    try:
        assert importlib.reload(stt).STT_MODEL == "gpt-transcribe"
    finally:
        monkeypatch.undo()
        importlib.reload(stt)


def test_accepts_iphone_mp4(people, fake_openai):
    res = login_as(people, "worker").post(PATH, files=[("audio", ("memo.m4a", b"x", "audio/mp4"))])

    assert res.status_code == 200


def test_no_api_key_returns_503(people, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    res = login_as(people, "worker").post(PATH, files=[AUDIO])

    assert res.status_code == 503
    assert "직접 입력" in res.json()["detail"]


def test_rejects_non_audio(people, fake_openai):
    res = login_as(people, "worker").post(
        PATH, files=[("audio", ("memo.txt", b"hi", "text/plain"))]
    )

    assert res.status_code == 415
    assert fake_openai == []


def test_rejects_empty_file(people, fake_openai):
    res = login_as(people, "worker").post(PATH, files=[("audio", ("memo.webm", b"", "audio/webm"))])

    assert res.status_code == 400
    assert fake_openai == []


def test_rejects_too_large_file(people, fake_openai):
    too_big = b"0" * (stt_api.MAX_AUDIO_BYTES + 1)

    res = login_as(people, "worker").post(
        PATH, files=[("audio", ("memo.webm", too_big, "audio/webm"))]
    )

    assert res.status_code == 413
    assert fake_openai == []


def test_openai_error_returns_502_without_leaking_body(people, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(
        stt.httpx,
        "post",
        lambda url, **kwargs: FakeResponse(401, text="Incorrect API key provided: sk-te****"),
    )

    res = login_as(people, "worker").post(PATH, files=[AUDIO])

    assert res.status_code == 502
    assert "401" in res.json()["detail"]
    assert "sk-" not in res.json()["detail"]


def test_network_error_returns_502(people, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    def broken_post(url, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(stt.httpx, "post", broken_post)

    res = login_as(people, "worker").post(PATH, files=[AUDIO])

    assert res.status_code == 502


HINT = "기공, 스패터, 언더컷, 오버랩, 과볼록, 과용입, 융합 불량, 용락"


def test_prompt_echo_on_silence_returns_empty(people, monkeypatch):
    """말소리가 없으면 모델이 용어 힌트를 그대로 받아 적는다(10-16 실측) — 빈 결과로 바꾼다."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(stt, "TERM_HINTS", {"ko": HINT})
    monkeypatch.setattr(stt.httpx, "post", lambda url, **kwargs: FakeResponse(200, {"text": HINT}))

    res = login_as(people, "worker").post(PATH, files=[AUDIO])

    assert res.status_code == 200
    assert res.json()["text"] == ""


def test_short_real_memo_with_defect_name_is_kept():
    """'기공'처럼 힌트에 있는 짧은 단어만 말해도 베끼기로 오인하면 안 된다."""
    assert not stt._is_prompt_echo("기공", HINT)
    assert not stt._is_prompt_echo("기공 발생해서 가스 유량을 다시 맞췄습니다", HINT)
    assert stt._is_prompt_echo("기공, 스패터, 언더컷, 오버랩, 과볼록, 과용입", HINT)
    assert not stt._is_prompt_echo("기공, 스패터, 언더컷, 오버랩, 과볼록, 과용입", None)
