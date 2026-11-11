"""시드 데이터. 없으면 로그인조차 안 되는 것들이다 (설계서 8장).

  python scripts/seed.py            # 스키마 만들고 시드
  python scripts/seed.py --reset    # 전부 지우고 다시

비밀번호는 코드에 넣지 않는다 (BR-04). 환경변수 SEED_PASSWORD로 받고,
없으면 무작위로 만들어 화면에 한 번만 찍는다.
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bcrypt  # noqa: E402
from sqlalchemy import func, select, text  # noqa: E402

from app.db.models import AppUser, Process  # noqa: E402
from app.db.session import SessionLocal, create_all  # noqa: E402

# 공정 = RH · LH (11-10, 소민 14절 R1). process_id 1 = RH · 2 = LH 로 고정 — 프론트가 이 값을 쓴다.
# (11-10 이전은 A·B라인 × 1~3공정 6행이었다. 기존 DB 는 scripts/migrate_rhlh.py 로 옮긴다.)
PROCESSES = [
    (1, "RH", "RH"),
    (2, "LH", "LH"),
]

# (사번, 이름, 역할, 담당 공정 code, 허용 언어 — 첫 값이 계정 언어). 작업자는 RH 또는 LH 하나다 (R4)
USERS = [
    # 사번은 UI 프로토타입(v80 로그인 안내)과 맞춘다 — 입사연도+순번 8자리 (2026-09-29)
    # 언어·관리자 이름은 프론트 시드(frontend/src/pages/workerLanguages.ts SEED · LoginPage 안내)와 같다 (10-30)
    # 담당 배정은 11-06 사용자 확정 (R9): RH = 김길동·크리스티나, LH = 박수진·독고수진
    ("20240001", "김길동", "WORKER", ["RH"], ["ko", "en"]),
    ("20240002", "크리스티나", "WORKER", ["RH"], ["id", "ko", "en"]),
    ("20240003", "박수진", "WORKER", ["LH"], ["th", "ko", "en"]),
    ("20240004", "독고수진", "WORKER", ["LH"], ["si", "ko", "en"]),
    ("20150031", "김관리", "MANAGER", [], ["ko"]),
]


def seed(reset: bool, set_password: bool = False) -> None:
    create_all(drop=reset)

    password = os.getenv("SEED_PASSWORD")
    generated = password is None
    if generated:
        password = secrets.token_urlsafe(9)
    # passlib 을 쓰지 않는다. 1.7.4 가 bcrypt 5.x 의 백엔드 탐지에서 깨진다.
    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")

    with SessionLocal() as s:
        # 공정 — 이미 있으면 건드리지 않는다. id 를 고정해 넣는다 (1 = RH · 2 = LH)
        by_code: dict[str, int] = {}
        for pid, code, name in PROCESSES:
            row = s.scalar(select(Process).where(Process.code == code))
            if row is None:
                row = Process(process_id=pid, code=code, name=name)
                s.add(row)
                s.flush()
            by_code[code] = row.process_id
        # 고정 id 를 직접 넣었으니 시퀀스를 그 뒤로 맞춘다 (다음 INSERT 가 1 을 다시 쓰지 않게)
        s.execute(
            text(
                "SELECT setval(pg_get_serial_sequence('process', 'process_id'), "
                "GREATEST((SELECT MAX(process_id) FROM process), 1))"
            )
        )

        # 사용자
        for login_id, name, role, assigned, langs in USERS:
            row = s.scalar(select(AppUser).where(AppUser.login_id == login_id))
            pids = [by_code[k] for k in assigned]
            if row is None:
                s.add(
                    AppUser(
                        login_id=login_id,
                        password_hash=pw_hash,
                        name=name,
                        role=role,
                        process_ids=pids,
                        language=langs[0],
                        allowed_languages=langs,
                    )
                )
            else:
                # 담당·언어는 관리자가 바꿀 수 있으므로(FR-26) 시드로 덮지 않는다 — 기존 DB 는 README 10-30 SQL.
                # 비밀번호만 --set-password 일 때 새 값으로 맞춘다 (팀 공통 시연 값 통일용).
                if set_password:
                    row.password_hash = pw_hash

        s.commit()

        n_proc = s.scalar(select(func.count()).select_from(Process))
        n_user = s.scalar(select(func.count()).select_from(AppUser))
        print(f"공정 {n_proc}개, 사용자 {n_user}명")

    if generated:
        print()
        print("=" * 56)
        print(f"  시드 비밀번호 (전원 공통): {password}")
        print("  이 값은 다시 표시되지 않는다. 팀에 따로 전달한다.")
        print("  고정하려면 SEED_PASSWORD 환경변수를 쓴다.")
        print("=" * 56)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="테이블을 전부 지우고 다시 만든다")
    ap.add_argument(
        "--set-password",
        action="store_true",
        help="이미 있는 시드 계정의 비밀번호도 SEED_PASSWORD 로 맞춘다",
    )
    args = ap.parse_args()
    seed(args.reset, args.set_password)
