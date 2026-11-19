"""환경에서 읽는 설정. 값이 없으면 로컬 단일 서버 기본값을 쓴다."""

from __future__ import annotations

from pathlib import Path

from app.env import env

# 세션 만료 시간. 설계서 9장 "미정"이라 환경 변수로 열어 둔다. 기본 8시간(교대 1회).
SESSION_TTL_HOURS = float(env("SESSION_TTL_HOURS", "8"))

# 세션 쿠키. HttpOnly라 스크립트가 못 읽는다. 로컬 HTTP라 Secure 는 기본 끔.
COOKIE_NAME = "wd_session"
COOKIE_SECURE = env("COOKIE_SECURE", "0") == "1"

# 시연은 명시적으로 켠 서버의 관리자만 허용한다. 일반 실행은 판정 생성·스트림을 막는다.
DEMO_MODE = env("DEMO_MODE", "0") == "1"

# 읽기 전용 접속 링크 (11-17, 발표용 QR). 두 값이 다 있어야 켜진다 — `/api/auth/view/<VIEW_LINK_KEY>` 로 들어오면
# 비밀번호 없이 VIEW_LINK_LOGIN_ID 계정의 읽기 전용 세션을 만든다 (api/auth.py). 키는 깃에 올리지 않는다 (BR-04).
VIEW_LINK_KEY = env("VIEW_LINK_KEY")
VIEW_LINK_LOGIN_ID = env("VIEW_LINK_LOGIN_ID")

# API 문서(/docs · /redoc · /openapi.json). 개발 PC 는 켠 채로 쓰고, 밖에 여는 서버는 끈다 (11-19) —
# 로그인 없이 API 목록이 전부 보인다. deploy/docker-compose.yml 이 "0" 을 준다.
API_DOCS = env("API_DOCS", "1") == "1"
# 임베딩 모델을 서버가 뜰 때 미리 읽는다 (11-19). 안 읽어 두면 재시작 뒤 첫 「비슷한 사례」가 14초쯤 걸린다.
# 모델(1.1GB)을 쓰는 프로세스(deploy 의 app)에서만 켠다.
EMBED_WARMUP = env("EMBED_WARMUP", "0") == "1"

# Intel 원본 폴더. weld_sample 의 미디어 경로가 이 아래 상대 경로다 (scripts/load_intel.py).
# 없으면 사진 응답이 404 다 — 판정 자체는 된다.
WELD_DATA_ROOT = env("WELD_DATA_ROOT")
# 현장 사진 폴더 (10-30 팀 결정 "현장 사진 추가", scripts/load_field.py). 현장 샘플의 sample_id 와
# image_paths 는 `field/` 로 시작하고 그 뒤가 이 폴더 기준 상대 경로다. BR-01 — 서버 PC 로컬에만 둔다.
FIELD_DATA_ROOT = env("FIELD_DATA_ROOT")
FIELD_PREFIX = "field/"
# 현장 지식에 직접 올린 사진이 놓이는 폴더 (11-06, 소민 요청 A3). 기본은 backend/media/knowhow — 깃 제외.
# 운영에서 오브젝트 스토리지로 옮기려면 이 값을 바꾸는 것이 아니라 api/knowhow.py 의 저장·응답 두 함수를 바꾼다.
KNOWHOW_MEDIA_ROOT = env(
    "KNOWHOW_MEDIA_ROOT", str(Path(__file__).resolve().parents[1] / "media" / "knowhow")
)


def is_field_sample(sample_id: str) -> bool:
    return sample_id.startswith(FIELD_PREFIX)


def media_file(rel_path: str) -> tuple[Path, Path] | None:
    """weld_sample 의 미디어 상대 경로 → (원본 루트, 절대 경로). `field/…` 는 FIELD_DATA_ROOT,
    나머지는 WELD_DATA_ROOT 아래다. 해당 루트가 설정돼 있지 않으면 None."""
    if rel_path.startswith(FIELD_PREFIX):
        root, rel = FIELD_DATA_ROOT, rel_path[len(FIELD_PREFIX) :]
    else:
        root, rel = WELD_DATA_ROOT, rel_path
    if not root:
        return None
    base = Path(root).resolve()
    return base, (base / rel).resolve()
