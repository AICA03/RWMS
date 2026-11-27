"""번역에 실패한 조치 메모를 볼 때마다 다시 번역하지 않는다 (11-23, 11-20 백엔드 점검 M5).

실패는 저장하지 않아서, 번역 서버가 죽어 있으면 그 메모를 여는 조회마다 번역을 다시 불렀다(건당 최대 30초).
실패한 (조치, 언어)는 `RETRY_AFTER_SEC` 동안 원문으로 답하고, 그 뒤에 다시 시도한다.
"""

from __future__ import annotations

from app.db.models import ActionRecord
from app.db.session import SessionLocal
from app.services import memo_translation, translate


def test_failed_translation_is_retried_only_after_a_while(monkeypatch):
    calls: list[str] = []

    def down(text, source, target, kind="memo"):
        calls.append(text)
        raise translate.TranslateError("번역 서버 죽음")

    clock = [1000.0]
    monkeypatch.setattr(translate, "translate", down)
    monkeypatch.setattr(memo_translation, "_failed_at", {})
    monkeypatch.setattr(memo_translation.time, "monotonic", lambda: clock[0])
    # 저장하지 않는 조치 — 실패하면 DB 에 쓰는 것이 없다
    action = ActionRecord(action_id=-1, content="[판정:결함] crack", content_language="en")
    original = ("[판정:결함] crack", "en")

    with SessionLocal() as db:
        assert memo_translation.localize(db, [action], "ko")[-1] == original
        assert memo_translation.localize(db, [action], "ko")[-1] == original
        assert len(calls) == 1  # 두 번째 조회는 번역을 부르지 않았다

        # 다른 언어는 따로 센다
        memo_translation.localize(db, [action], "th")
        assert len(calls) == 2

        clock[0] += memo_translation.RETRY_AFTER_SEC + 1
        memo_translation.localize(db, [action], "ko")
        assert len(calls) == 3  # 시간이 지나면 다시 시도한다
