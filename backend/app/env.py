"""`.env` 를 환경 변수로 올린다. 설정을 읽는 모듈이 가장 먼저 import 한다.

찾는 순서: 저장소 루트 `.env` → `backend/.env`. 둘 다 있으면 루트가 먼저이고, 이미
셸에 있는 변수는 덮지 않는다 (명령 앞에 붙인 값이 이긴다). 파일이 없으면 아무것도
안 한다. `.env` 는 커밋하지 않는다 (CONVENTION 3.3). 형식은 `.env.example`.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_BACKEND = Path(__file__).resolve().parents[1]


def env(name: str, default: str | None = None) -> str | None:
    """환경 변수. `.env.example` 관례대로 빈 값은 없는 것으로 본다."""
    value = os.getenv(name)
    return value if value not in (None, "") else default


for _candidate in (_BACKEND.parent / ".env", _BACKEND / ".env"):
    if _candidate.is_file():
        load_dotenv(_candidate, override=False)
