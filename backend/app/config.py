"""환경에서 읽는 설정. 값이 없으면 로컬 단일 서버 기본값을 쓴다."""

from __future__ import annotations

import os

# 세션 만료 시간. 설계서 9장 "미정"이라 환경 변수로 열어 둔다. 기본 8시간(교대 1회).
SESSION_TTL_HOURS = float(os.getenv("SESSION_TTL_HOURS", "8"))

# 세션 쿠키. HttpOnly라 스크립트가 못 읽는다. 로컬 HTTP라 Secure 는 기본 끔.
COOKIE_NAME = "wd_session"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0") == "1"

# Intel 원본 폴더. weld_sample 의 미디어 경로가 이 아래 상대 경로다 (scripts/load_intel.py).
# 없으면 사진 응답이 404 다 — 판정 자체는 된다.
WELD_DATA_ROOT = os.getenv("WELD_DATA_ROOT") or None
