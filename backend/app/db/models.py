"""스키마의 진실. 데이터베이스_설계서.md v1.3(테이블 11개)을 코드로 옮긴 것이다.

문서와 이 파일이 다르면 이 파일이 기준이다. 대신 컬럼을 바꾸면 설계서도
같이 고친다 (BR-05, BR-14).
"""

from __future__ import annotations

import datetime as dt

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.services.languages import DEFAULT_LANGUAGE

# 노하우 임베딩 차원. intfloat/multilingual-e5-base (설계서 3.7)
EMBEDDING_DIM = 768


class Base(DeclarativeBase):
    pass


def _pk() -> Mapped[int]:
    return mapped_column(BigInteger, primary_key=True, autoincrement=True)


def _now() -> Mapped[dt.datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ── 원본 데이터 ────────────────────────────────────────────────────


class WeldSample(Base):
    """용접 작업물 1개. manifest.csv 한 행이 이 테이블 한 행이 된다.

    배치 파라미터와 미디어 경로를 함께 둔다 (설계서 3.1). 원본이 이미
    샘플당 1행으로 파라미터를 반복해 담고 있어 batch 테이블을 따로 두지
    않는다.
    """

    __tablename__ = "weld_sample"

    # 실측 최대 78자(manifest.csv SUBDIRS). 여유를 두고 128.
    sample_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    # BR-02 분할의 키. 컬럼이지만 학습·검증·시험 분할은 이 값 단위로만 한다.
    batch_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(String(40))
    split: Mapped[str | None] = mapped_column(String(10))

    current_a: Mapped[float | None] = mapped_column(Numeric(6, 2))
    voltage_v: Mapped[float | None] = mapped_column(Numeric(6, 2))
    gas_bar: Mapped[float | None] = mapped_column(Numeric(5, 2))
    robot_speed_cpm: Mapped[float | None] = mapped_column(Numeric(7, 2))
    weld_type: Mapped[str | None] = mapped_column(String(20))
    steel_type: Mapped[str | None] = mapped_column(String(20))
    thickness_mm: Mapped[float | None] = mapped_column(Numeric(4, 1))

    # 배열 순서가 촬영 각도 순번(0~4)이다.
    image_paths: Mapped[list | None] = mapped_column(JSONB)
    audio_path: Mapped[str | None] = mapped_column(String(500))
    sensor_path: Mapped[str | None] = mapped_column(String(500))

    created_at: Mapped[dt.datetime] = _now()


# ── 조직·계정 ──────────────────────────────────────────────────────


class Process(Base):
    """공정 = RH · LH, 2행 (v1.17, 11-10 · 소민 14절). 접근 제어의 최소 단위다 (설계서 3.9).

    v1.16 까지는 A·B라인 × 1~3공정 6행이었다. 실제 공장의 공정은 좌우 둘뿐이고 판정의 공정은 부품
    side 로 정해지므로(services/part_side.py) 「라인」은 없앴다. process_id 는 1 = RH · 2 = LH 로 고정한다
    (seed.py · scripts/migrate_rhlh.py). 프론트가 이 값을 그대로 쓴다.
    """

    __tablename__ = "process"
    __table_args__ = (CheckConstraint("code IN ('RH','LH')", name="ck_process_code"),)

    process_id: Mapped[int] = _pk()
    code: Mapped[str] = mapped_column(String(2), nullable=False, unique=True)
    name: Mapped[str | None] = mapped_column(String(50))


class AppUser(Base):
    """사번 계정. 역할과 담당 공정 목록이 접근 제어의 주체다 (설계서 3.10)."""

    __tablename__ = "app_user"
    __table_args__ = (CheckConstraint("role IN ('WORKER','MANAGER')", name="ck_app_user_role"),)

    user_id: Mapped[int] = _pk()
    login_id: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    org: Mapped[str | None] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    # 음성 메모를 듣고 메모를 보여 줄 언어 (10-26, services/languages.py). 기본 한국어 — 프론트 기본값과 같다
    language: Mapped[str] = mapped_column(
        String(5), nullable=False, default=DEFAULT_LANGUAGE, server_default=DEFAULT_LANGUAGE
    )
    # 관리자가 정한 이 계정의 허용 언어 (10-28, API_REQUESTS.md 10절). language 는 이 안에 있어야 한다
    allowed_languages: Mapped[list[str]] = mapped_column(
        ARRAY(String(5)),
        nullable=False,
        default=lambda: [DEFAULT_LANGUAGE],
        server_default="{" + DEFAULT_LANGUAGE + "}",
    )
    # 담당 공정 목록. 배열이라 FK가 없어 원소 검증은 애플리케이션이 한다.
    process_ids: Mapped[list[int] | None] = mapped_column(ARRAY(BigInteger))
    created_at: Mapped[dt.datetime] = _now()


class UserSession(Base):
    """로그인 세션. NFR-12의 '로그아웃 시 폐기'를 위해 테이블로 둔다."""

    __tablename__ = "user_session"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("app_user.user_id"), nullable=False)
    # 로그인 시점의 담당 공정. 근무 중 담당이 바뀌어도 이 세션에는 반영되지 않는다 (설계서 3.11)
    process_ids: Mapped[list[int] | None] = mapped_column(ARRAY(BigInteger))
    issued_at: Mapped[dt.datetime] = _now()
    expires_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    revoked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # 읽기 전용 접속 링크로 만든 세션 (11-17). 조회만 되고 바꾸는 요청은 403 이다 (api/deps.py)
    read_only: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )


# ── 판정 ───────────────────────────────────────────────────────────


class Inspection(Base):
    """판정 1건. 1:1로 붙는 것을 전부 흡수했다 — 채널 점수·심각도·환경.

    process_id가 접근 제어의 기준이다. NULL이면 권한 구멍이 생기므로
    NOT NULL이다 (설계서 3.2).
    """

    __tablename__ = "inspection"
    __table_args__ = (
        CheckConstraint("status IN ('NORMAL','DEFECT','HOLD')", name="ck_inspection_status"),
        CheckConstraint(
            "severity_grade IS NULL OR severity_grade IN ('USE_AS_IS','REPAIR','REJECT')",
            name="ck_inspection_severity",
        ),
        Index("ix_inspection_process", "process_id"),
        Index("ix_inspection_inspected_at", "inspected_at"),
    )

    inspection_id: Mapped[int] = _pk()
    sample_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("weld_sample.sample_id"), nullable=False
    )
    process_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("process.process_id"), nullable=False
    )

    status: Mapped[str] = mapped_column(String(10), nullable=False)
    threshold: Mapped[float] = mapped_column(Numeric(4, 3), nullable=False, default=0.800)
    is_conflict: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    inspected_at: Mapped[dt.datetime] = _now()

    # 채널별 결과. 채널이 3개로 고정이라 행이 아니라 컬럼으로 둔다.
    # 값을 합치는 것이 아니라 각각 보존한다 (S-04 병렬 표시).
    # 판정에 쓴 사진의 순번 (weld_sample.image_paths 인덱스, 0~4). 판정 단위는 사진 1장이다
    # (2026-09-29 결정 — 현장은 샘플당 카메라 1대). NULL 이면 사진 없이 판정(=image_missing).
    image_no: Mapped[int | None] = mapped_column(SmallInteger)
    image_score: Mapped[float | None] = mapped_column(Numeric(5, 4))
    image_missing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # 세트 판정(10-28 결정: 제품 1개 = 비드 사진 5장)이면 비드별 결과. 단일 사진 판정(image_no 있음)이면 NULL.
    # [{bead_no, image_no, status, image_score, defects:[{defect_code, probability, is_over_threshold}]}]
    beads: Mapped[list | None] = mapped_column(JSONB)
    audio_score: Mapped[float | None] = mapped_column(Numeric(5, 4))
    audio_missing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sensor_score: Mapped[float | None] = mapped_column(Numeric(5, 4))
    sensor_missing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # 심각도는 사람만 채운다. NULL이면 아직 판단하지 않은 것이다 (AIR-06).
    severity_grade: Mapped[str | None] = mapped_column(String(20))
    severity_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("app_user.user_id"))
    severity_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    severity_note: Mapped[str | None] = mapped_column(Text)

    # 환경 기록. 화면 S-00·S-06이 판정 단위로 입력한다.
    env_conditions: Mapped[dict | None] = mapped_column(JSONB)
    env_note: Mapped[str | None] = mapped_column(Text)
    env_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("app_user.user_id"))
    env_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class InspectionDefect(Base):
    """결함 11종의 확률. 다중 라벨이라 행으로 쌓는다 (설계서 3.3).

    변형(Warping)은 2026-09-23 제거됐다. 코드는 C01~C11 (설계서 4장) — C10 작업 누락 · C11 편용접은
    현장 모델 클래스로 10-30 추가. CHECK 로 막는다.

    임계값 미만도 저장한다. 임계값을 바꿔 재판정할 때 모델을 다시 돌리지
    않기 위해서다.
    """

    __tablename__ = "inspection_defect"
    __table_args__ = (
        CheckConstraint(
            "defect_code IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09','C10','C11')",
            name="ck_inspection_defect_code",
        ),
    )

    inspection_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("inspection.inspection_id"), primary_key=True
    )
    defect_code: Mapped[str] = mapped_column(String(3), primary_key=True)
    # 이미지 5장 확률의 산술평균 (설계서 3.2 집계 규칙)
    probability: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False)
    is_over_threshold: Mapped[bool] = mapped_column(Boolean, nullable=False)


# ── 사람의 대응 ────────────────────────────────────────────────────


class ActionRecord(Base):
    """조치·재검사. 한 판정에 여러 번 달린다 (설계서 3.4).

    재검사는 새 판정을 만들지 않는다. result_status로만 남긴다.
    """

    __tablename__ = "action_record"
    __table_args__ = (
        # FR-06 수용 기준의 "재검사 상태(정상/부분개선/동일/다른불량 등)".
        # 다른 코드 컬럼은 전부 제약이 걸려 있는데 여기만 비어 있었다.
        CheckConstraint(
            "result_status IS NULL OR result_status IN "
            "('NORMAL','PARTIAL_IMPROVED','SAME','OTHER_DEFECT')",
            name="ck_action_result_status",
        ),
    )

    action_id: Mapped[int] = _pk()
    inspection_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("inspection.inspection_id"), nullable=False, index=True
    )
    # 작성자가 쓴 언어 그대로 저장한다 (11-02 개편. 10-26~11-02 는 영어로 번역해 저장했다)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # 작업자가 쓴(말한) 언어. NULL 이면 다국어 도입 전 기록
    source_language: Mapped[str | None] = mapped_column(String(5))
    # content 가 실제로 어떤 언어인지 (11-02). 새 기록은 'en'(11-16 영어 저장), 11-02~11-16 기록은 쓴 언어 그대로.
    # NULL 이면 언어를 모르는 기록 — 번역 없이 원문 그대로 보여 준다
    content_language: Mapped[str | None] = mapped_column(String(5))
    # 바꾼 항목만 담기 위해 JSON으로 둔다.
    param_before: Mapped[dict | None] = mapped_column(JSONB)
    param_after: Mapped[dict | None] = mapped_column(JSONB)
    result_status: Mapped[str | None] = mapped_column(String(20))
    performed_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("app_user.user_id"), nullable=False
    )
    performed_at: Mapped[dt.datetime] = _now()


class ActionRecordTranslation(Base):
    """조치 기록 content 의 언어별 번역 (10-26). 볼 때마다 번역하지 않도록 한 번 만든 것을 다시 쓴다.

    조치 기록을 지우면 같이 지워진다. 번역 모델을 바꾸면 이 테이블만 비우면 된다.
    """

    __tablename__ = "action_record_translation"

    action_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("action_record.action_id", ondelete="CASCADE"),
        primary_key=True,
    )
    language: Mapped[str] = mapped_column(String(5), primary_key=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[dt.datetime] = _now()


class Notice(Base):
    """전체 공지 (10-28, API_REQUESTS.md 8절). 관리자가 쓰고 작업자 요약 팝업·화면 위 띠에 보인다.

    게시 중 = closed_at 이 없고 (ends_at 이 없거나 아직 안 지남). 게시 중인 공지는 하나만 —
    새로 올리면 게시 중이던 것은 그 시각으로 닫힌다. 지난 공지도 목록에 남는다.
    """

    __tablename__ = "notice"

    notice_id: Mapped[int] = _pk()
    content: Mapped[str] = mapped_column(String(500), nullable=False)
    # 쓴 사람 계정 언어 (translations 의 원문 언어)
    source_language: Mapped[str] = mapped_column(String(5), nullable=False)
    # 언어 코드 → 번역문. 저장 시점에 외부 번역 API 로 만들고, 실패한 언어는 빈 문자열
    translations: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("app_user.user_id"), nullable=False
    )
    created_at: Mapped[dt.datetime] = _now()
    ends_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # 공지 대상 공정(11-27, 노션 11/27 B안). NULL = 전체, 배열 = 그 공정 담당자만. 게시 중은 「같은 대상」끼리 하나다.
    # 이미 있는 DB: ALTER TABLE notice ADD COLUMN IF NOT EXISTS target_process_ids BIGINT[];  (README 「따라잡기」)
    target_process_ids: Mapped[list[int] | None] = mapped_column(ARRAY(BigInteger))


class ProcessDefectThreshold(Base):
    """공정별 · 결함 코드별 판정 임계값 (11-27, 프론트 요청 · 노션 11/26 → 11/27 B안).

    행이 없는 (공정, 코드)는 서버 설정(`DISPLAY_THRESHOLDS` → `DISPLAY_THRESHOLD`)을 쓴다 — 11-27 팀장 결정값이
    초기값이다. 관리자가 공정 관리 화면에서 저장하면 행이 생기고, 그 공정의 새 판정과 과거 모델 판정에 같이
    적용된다 (services/defect_thresholds.py). 확률 열(inspection_defect.probability)과 같은 소수 넷째 자리.
    """

    __tablename__ = "process_defect_threshold"
    __table_args__ = (
        CheckConstraint(
            "defect_code IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09','C10','C11')",
            name="ck_process_defect_threshold_code",
        ),
        CheckConstraint(
            "threshold >= 0 AND threshold <= 1", name="ck_process_defect_threshold_range"
        ),
    )

    process_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("process.process_id"), primary_key=True
    )
    defect_code: Mapped[str] = mapped_column(String(3), primary_key=True)
    threshold: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False)
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("app_user.user_id"))
    updated_at: Mapped[dt.datetime] = _now()


class Task(Base):
    """공정 단위 TASK. 결함·보류 판정에만 생긴다 (설계서 3.5).

    status는 확인 축(2값), completed_at은 조치 축이다. B-8.5가 갈라놓은
    두 축이라 서로를 바꾸지 않는다.
    """

    __tablename__ = "task"
    __table_args__ = (
        CheckConstraint("status IN ('NEW','ACKNOWLEDGED')", name="ck_task_status"),
        CheckConstraint(
            "ack_source IS NULL OR ack_source IN ('EXPLICIT','ACTION_SAVED')",
            name="ck_task_ack_source",
        ),
        Index("ix_task_completed_at", "completed_at"),
    )

    task_id: Mapped[int] = _pk()
    inspection_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("inspection.inspection_id"), nullable=False, unique=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="NEW")

    acknowledged_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("app_user.user_id"))
    acknowledged_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    ack_source: Mapped[str | None] = mapped_column(String(20))

    # NULL이면 미처리. 교대해도 실제 처리까지 승계된다 (FR-25).
    completed_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("app_user.user_id"))
    completed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[dt.datetime] = _now()


class DailyBeadDefect(Base):
    """연속 판정 도입 전의 일 누적 결함 이력을 보존한다."""

    __tablename__ = "daily_bead_defect"

    work_date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    process_id: Mapped[int] = mapped_column(ForeignKey("process.process_id"), primary_key=True)
    bead_no: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    defect_code: Mapped[str] = mapped_column(String(3), primary_key=True)
    sample_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    inspection_id: Mapped[int] = mapped_column(
        ForeignKey("inspection.inspection_id", ondelete="CASCADE"), nullable=False
    )


class DailyBeadObservation(Base):
    """제품별 첫 유효 비드 판정과 그 시점까지 연속 검출된 결함별 횟수."""

    __tablename__ = "daily_bead_observation"
    __table_args__ = (
        UniqueConstraint("work_date", "process_id", "bead_no", "sample_id"),
        Index("ix_bead_observation_latest", "work_date", "process_id", "bead_no", "observation_id"),
    )

    observation_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    work_date: Mapped[dt.date] = mapped_column(Date)
    process_id: Mapped[int] = mapped_column(ForeignKey("process.process_id"))
    bead_no: Mapped[int] = mapped_column(SmallInteger)
    sample_id: Mapped[str] = mapped_column(String(128))
    inspection_id: Mapped[int] = mapped_column(
        ForeignKey("inspection.inspection_id", ondelete="CASCADE")
    )
    streaks: Mapped[dict[str, int]] = mapped_column(JSON().with_variant(JSONB, "postgresql"))


class SupervisorCall(Base):
    """관리자 호출. 분석 결과 알림과 별도 기능이다 (설계서 3.6).

    대상 작업 없이도 호출할 수 있어 inspection_id가 nullable이고,
    그래서 process_id를 따로 둔다.
    """

    __tablename__ = "supervisor_call"
    __table_args__ = (
        CheckConstraint(
            "(requested_by IS NOT NULL AND bead_no IS NULL AND defect_code IS NULL) OR "
            "(requested_by IS NULL AND inspection_id IS NOT NULL "
            "AND bead_no IS NOT NULL AND defect_code IS NOT NULL)",
            name="ck_call_request_origin",
        ),
    )

    call_id: Mapped[int] = _pk()
    requested_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("app_user.user_id"))
    bead_no: Mapped[int | None] = mapped_column(SmallInteger)
    defect_code: Mapped[str | None] = mapped_column(String(3))
    inspection_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("inspection.inspection_id")
    )
    process_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("process.process_id"), nullable=False
    )
    requested_at: Mapped[dt.datetime] = _now()
    seen_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # 관리자 처리 완료 (10-13, 설계서 v1.7). 확인(seen) 뒤에만 완료할 수 있다 — API 가 지킨다
    completed_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("app_user.user_id"))
    completed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


# ── 지식·산출물 ────────────────────────────────────────────────────


class Shift(Base):
    """근무 예정 (근무자 관리 캘린더, 10-21 · API_REQUESTS.md 3절). 실제 출퇴근 기록이 아니다.

    `overnight` 면 `end` 는 다음 날 시각이다 (최종 HTML 의 야간 체크와 같다).
    같은 사람의 시간 겹침은 API 가 409 로 막는다 — DB 제약으로는 못 건다.
    """

    __tablename__ = "shift"

    shift_id: Mapped[int] = _pk()
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("app_user.user_id"), nullable=False, index=True
    )
    date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    start: Mapped[dt.time] = mapped_column(Time, nullable=False)
    end: Mapped[dt.time] = mapped_column(Time, nullable=False)
    overnight: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    task: Mapped[str] = mapped_column(String(60), nullable=False)
    created_at: Mapped[dt.datetime] = _now()


class Knowhow(Base):
    """노하우. RAG는 defect_codes로 1차 필터 후 embedding으로 2차 검색한다."""

    __tablename__ = "knowhow"
    __table_args__ = (
        # 배열 컨테인먼트 질의(defect_codes @> / &&)를 위한 GIN
        Index("ix_knowhow_defect_codes", "defect_codes", postgresql_using="gin"),
    )

    knowhow_id: Mapped[int] = _pk()
    author_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("app_user.user_id"), nullable=False
    )
    title: Mapped[str | None] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    conditions: Mapped[dict | None] = mapped_column(JSONB)
    defect_codes: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    # 벡터 인덱스는 만들지 않는다. 수백 건이면 정확 탐색이 더 빠르다.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    created_at: Mapped[dt.datetime] = _now()
    # 10-29 · 현장 지식 번역 (API_REQUESTS.md 12절, 공지와 같은 방식). 원문 언어는 작성자 계정 언어.
    # translations 는 언어 코드 → {title, content, situation, judgment, caution, other} — 저장 때
    # 외부 번역 API 로 만들고 실패한 칸은 넣지 않는다 (화면이 원문을 보인다). 옛 글은 'ko'·{}
    source_language: Mapped[str] = mapped_column(
        String(5), nullable=False, default=DEFAULT_LANGUAGE, server_default=DEFAULT_LANGUAGE
    )
    translations: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )


class KnowhowPhoto(Base):
    """현장 지식에 직접 올린 사진 (v1.16, 11-06 · 소민 요청 A3). 글 1건에 최대 5장.

    파일은 DB 에 없고 `KNOWHOW_MEDIA_ROOT` 아래 `rel_path` 다 — 샘플 사진과 같은 "경로만 저장" 원칙.
    글이 지워지면 행도 같이 지워진다(ON DELETE CASCADE). 파일은 API 가 지운다.
    """

    __tablename__ = "knowhow_photo"

    photo_id: Mapped[int] = _pk()
    knowhow_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("knowhow.knowhow_id", ondelete="CASCADE"), nullable=False, index=True
    )
    # `<knowhow_id>/<무작위 16자>.jpg|png` — 루트 기준 상대 경로
    rel_path: Mapped[str] = mapped_column(String(80), nullable=False)
    content_type: Mapped[str] = mapped_column(String(20), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[dt.datetime] = _now()


class Report(Base):
    """보고서·인수인계. confirmed_at이 비어 있으면 초안이다 (FR-08)."""

    __tablename__ = "report"
    __table_args__ = (
        # 10-21: 최종 HTML 의 보고서 5종(QUALITY·PERFORMANCE·CHANGE·NONCONFORMANCE·NOTICE) + 인수인계
        CheckConstraint(
            "report_type IN ('QUALITY','HANDOVER','PERFORMANCE','CHANGE','NONCONFORMANCE','NOTICE')",
            name="ck_report_type",
        ),
    )

    report_id: Mapped[int] = _pk()
    report_type: Mapped[str] = mapped_column(String(20), nullable=False)
    period_from: Mapped[dt.date | None] = mapped_column(Date)
    period_to: Mapped[dt.date | None] = mapped_column(Date)
    # 10-21: 라인·공정 범위(없으면 전체) · 종류별 입력값(목표 불량률, 변경 시점·내용, 대상 판정 id)
    process_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("process.process_id"))
    params: Mapped[dict | None] = mapped_column(JSONB)
    draft_content: Mapped[str] = mapped_column(Text, nullable=False)
    # 10-21: 구역별 초안 [{"title", "text", "evidence": [inspection_id...]}] — 최종 HTML 의 buildSections
    sections: Mapped[list | None] = mapped_column(JSONB)
    final_content: Mapped[str | None] = mapped_column(Text)
    # [{"source_type": "KNOWHOW"|"INSPECTION"|"ACTION", "source_id": "...", "inspection_id"?: n}]
    citations: Mapped[list | None] = mapped_column(JSONB)
    confirmed_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("app_user.user_id"))
    confirmed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = _now()


class DriveInboxFile(Base):
    """Drive 수신함에서 본 사진 한 장 (11-11, services/drive_inbox.py). 한 번 처리한 파일은 다시 보지 않는다.

    DONE = 판정까지 감 · HOLD = 사람이 봐야 함(짝 없음·비드 수 안 맞음) · ERROR = 처리 중 오류.
    Drive 쪽 파일은 건드리지 않는다(읽기 전용) — 무엇을 처리했는지는 이 표가 기억한다.
    """

    __tablename__ = "drive_inbox_file"
    __table_args__ = (
        CheckConstraint("status IN ('DONE','HOLD','ERROR')", name="ck_drive_inbox_status"),
        CheckConstraint("side IN ('RH','LH')", name="ck_drive_inbox_side"),
    )

    file_id: Mapped[str] = mapped_column(String(128), primary_key=True)  # Drive 파일 ID
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    side: Mapped[str] = mapped_column(String(2), nullable=False)  # 올린 폴더 = RH · LH
    taken_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(10), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    # 판정으로 이어진 경우만. 판정을 지워도 이 기록은 남는다 — FK 를 걸지 않는다
    sample_id: Mapped[str | None] = mapped_column(String(128))
    inspection_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[dt.datetime] = _now()
