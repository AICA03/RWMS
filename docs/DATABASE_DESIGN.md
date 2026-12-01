# 데이터베이스 설계서

_실증-03 · 로봇 용접 품질 이상 탐지·대응 AI 시스템_
_v1.21 · 2026-11-17 · 상태: **구현 기준** · 테이블 15 · 공정 RH·LH 2행(라인 폐지) · 결함 코드 11종 (C01~C11) · 판정 단위 세트(제품 1개 = 비드 사진 5장, `inspection.beads`) · 호출 요청→확인→완료 · 보고서 5종 · 근무 예정 · 메모 다국어(영어 저장 · 볼 때 번역) · 전체 공지·현장 지식 언어별 번역_

---

## 1. 문서 정보

| 항목 | 내용 |
|---|---|
| 근거 문서 | `요구사항_정의서_명세서_v2.3_정본.docx` — A-7 ① 업무 사전 · A-7 ② 개체·관계 모델 · Part B<br>`REQUIREMENTS_v2.md`(2026-09-18) — 계정·역할·TASK·화면 · FR-20~27 · B-8 운영 규칙<br>`USER_SCENARIOS_v2.md`(2026-09-18) — 접근 범위 · US-01~17 |
| 대상 DBMS | **PostgreSQL + pgvector** |
| 테이블 수 | **11** (v1.0의 20개에서 9개를 컬럼으로 흡수) |
| 예상 행 수 | 약 5만 5천 |

### 진실의 출처

**스키마의 진실은 ORM 모델에 둔다.** 이 문서는 *무엇을 담고 왜 이렇게
설계했는가*를 적는다. 컬럼을 코드에서 바꾸고 이 문서를 안 고치면 그 순간부터
문서가 거짓말을 시작하므로, 둘이 다르면 **코드가 기준**이다.

단 개체·관계와 코드 값 정의는 이 문서가 기준이다. 코드가 이를 벗어나면
BR-05(공통 계약 임의 변경 금지) 위반이다.

### 요구 문서를 읽을 때

`REQUIREMENTS_v2.md` B-9는 칸이 두 개다 — `확정된 범위`와 `확인할 세부사항`.
**왼쪽 칸을 먼저 읽는다.** 오른쪽만 보면 이미 정해진 것을 미결로 착각한다.

### 설계 원칙

- **개체가 곧 테이블은 아니다.** 요구사항 A-7 ②의 개체 목록은 업무 개념이지
  스키마가 아니다. 1:1 관계와 개수가 고정된 속성은 컬럼으로 접는다.
- 결함은 **다중 라벨**이다. 결함 종류를 컬럼으로 두지 않고 **행으로 쌓는다**
  (`inspection_defect`). 컬럼으로 두면 결함이 늘 때마다 스키마를 바꿔야 한다.
- 채널 판정은 **값을 합치지 않는다.** 채널별 점수를 각각 보존해 화면에서
  병렬로 보여준다 (A-7 ③).
- 원본 미디어(JPG·FLAC·CSV)는 **DB에 넣지 않고 경로만 저장한다.**
- 사람이 판단·기록한 것은 **누가 했는지**를 반드시 남긴다 (A-7 ② 사용자 개체).
- **접근 제어의 기준은 공정이다.** 판정에 공정을 달고, 모든 조회가 한 조건을
  거치게 한다 (5장).
- Intel 원본 메타데이터와 서비스 운영 데이터를 **섞지 않는다.**

---

## 2. 개념 설계 (ERD)

```mermaid
erDiagram
    weld_sample ||--o{ inspection : "판정"

    process ||--o{ inspection      : "판정 공정"
    process ||--o{ supervisor_call : "호출 공정"
    process ||--o{ daily_bead_defect : "반복 결함 공정"
    process ||--o{ daily_bead_observation : "연속 판정 공정"
    process ||--o{ report          : "범위 공정"

    inspection ||--o{ inspection_defect : "결함"
    inspection ||--o{ action_record     : "조치"
    inspection ||--o| task              : "TASK"
    inspection o|--o{ supervisor_call   : "대상"
    inspection ||--o{ daily_bead_defect : "최초 검출"
    inspection ||--o{ daily_bead_observation : "최초 유효 판정"

    app_user ||--o{ user_session    : "세션"
    app_user ||--o{ inspection      : "심각도·환경 기록자"
    app_user ||--o{ action_record   : "수행자"
    app_user ||--o{ task            : "확인자·완료자"
    app_user o|--o{ supervisor_call : "수동 요청자"
    app_user ||--o{ knowhow         : "작성자"
    app_user ||--o{ report          : "확정자"
    app_user ||--o{ shift           : "근무자"

    weld_sample {
        varchar sample_id PK
        varchar batch_id
        varchar category
        varchar split
        decimal current_a
        decimal voltage_v
        decimal gas_bar
        decimal robot_speed_cpm
        varchar weld_type
        varchar steel_type
        decimal thickness_mm
        json image_paths
        varchar audio_path
        varchar sensor_path
        timestamp created_at
    }
    inspection {
        bigint inspection_id PK
        varchar sample_id FK
        bigint process_id FK
        varchar status
        decimal threshold
        boolean is_conflict
        timestamp inspected_at
        decimal image_score
        boolean image_missing
        decimal audio_score
        boolean audio_missing
        decimal sensor_score
        boolean sensor_missing
        varchar severity_grade
        bigint severity_by FK
        timestamp severity_at
        text severity_note
        json env_conditions
        text env_note
        bigint env_by FK
        timestamp env_at
    }
    inspection_defect {
        bigint inspection_id PK
        char defect_code PK
        decimal probability
        boolean is_over_threshold
    }
    action_record {
        bigint action_id PK
        bigint inspection_id FK
        text content
        json param_before
        json param_after
        varchar result_status
        bigint performed_by FK
        timestamp performed_at
    }
    task {
        bigint task_id PK
        bigint inspection_id FK
        varchar status
        bigint acknowledged_by FK
        timestamp acknowledged_at
        varchar ack_source
        bigint completed_by FK
        timestamp completed_at
        timestamp created_at
    }
    supervisor_call {
        bigint call_id PK
        bigint requested_by FK
        bigint inspection_id FK
        bigint process_id FK
        smallint bead_no
        varchar defect_code
        timestamp requested_at
        timestamp seen_at
        bigint completed_by FK
        timestamp completed_at
    }
    daily_bead_defect {
        date work_date PK
        bigint process_id PK,FK
        smallint bead_no PK
        varchar defect_code PK
        varchar sample_id PK
        bigint inspection_id FK
    }
    daily_bead_observation {
        bigint observation_id PK
        date work_date
        bigint process_id FK
        smallint bead_no
        varchar sample_id
        bigint inspection_id FK
        jsonb streaks
    }
    knowhow {
        bigint knowhow_id PK
        bigint author_id FK
        varchar title
        text content
        json conditions
        array defect_codes
        vector embedding
        timestamp created_at
    }
    report {
        bigint report_id PK
        varchar report_type
        date period_from
        date period_to
        bigint process_id FK
        json params
        text draft_content
        json sections
        text final_content
        json citations
        bigint confirmed_by FK
        timestamp confirmed_at
        timestamp created_at
    }
    shift {
        bigint shift_id PK
        bigint user_id FK
        date date
        time start
        time end
        boolean overnight
        varchar task
        timestamp created_at
    }
    process {
        bigint process_id PK
        varchar line_code
        smallint process_no
        varchar name
    }
    app_user {
        bigint user_id PK
        varchar login_id
        varchar password_hash
        varchar name
        varchar org
        varchar role
        array process_ids
        timestamp created_at
    }
    user_session {
        varchar session_id PK
        bigint user_id FK
        array process_ids
        timestamp issued_at
        timestamp expires_at
        timestamp revoked_at
    }
```

타입은 읽기 쉽도록 표준 SQL 표기로 적었다. PostgreSQL 대응은 7장에 있다.
컬럼의 의미와 설계 이유는 3장에 있다.

`app_user`에서 나가는 화살표가 여덟 개다. **사람이 판단·기록한 것은 누가 했는지
반드시 남긴다**는 설계 원칙이 그대로 드러난 모양이다.

`inspection`이 21컬럼, `weld_sample`이 15컬럼으로 가장 넓다. 각각 판정 1건과
샘플 1건에 1:1로 붙는 것을 전부 흡수했기 때문이다.

---

## 2-1. 테이블 14개 — 무엇을 담고 왜 있는가

**"이 테이블은 무엇을 담는가"** 와 **"왜 따로 있어야 하는가"** 에 각각 답한다.
뒤쪽에 답이 없으면 지운다.

v1.0은 20개였다. 요구사항 A-7 ②의 개체를 거의 1:1로 테이블로 옮긴 결과인데,
**개체가 곧 테이블이어야 할 이유는 없다.** 9개를 컬럼으로 접어 11개로 줄였고, v1.8 에서 근무 예정(`shift`), v1.9 에서 조치 번역(`action_record_translation`)을 하나씩 더했다.

### 원본 데이터

| 테이블 | 무엇을 담는가 | 왜 따로 있어야 하는가 | 근거 |
|---|---|---|---|
| `weld_sample` | 용접 작업물 1개. Intel `manifest.csv`의 한 행이 그대로 들어온다 — 정답 라벨, 배치 ID, 공정 파라미터 7종, 이미지·오디오·센서 파일 경로 | **판정의 대상**이다. 모든 판정이 이 행을 가리킨다. 라벨과 분할 키가 여기 있어 학습·평가도 이 테이블을 읽는다 | A-7 ① |

### 판정 — 모델과 규칙이 채운다

| 테이블 | 무엇을 담는가 | 왜 따로 있어야 하는가 | 근거 |
|---|---|---|---|
| `inspection` | 작업물 1개를 검사한 결과 1건. 최종 상태(정상/결함/보류), 세 채널의 이상 점수, 어느 공정에서 나왔는지, 그리고 사람이 나중에 채우는 심각도와 환경 기록 | **모든 화면과 모든 권한 검사가 여기서 시작한다.** `process_id`가 접근 제어의 기준이고, 통계·이력·TASK가 전부 이 행을 센다 | FR-02 · FR-22 |
| `inspection_defect` | 판정 1건에 대한 **결함 11종의 확률**. 임계값을 넘었는지 여부도 함께 | 결함이 **다중 라벨**이라 한 판정에 여러 행이 붙는다. 컬럼으로 펴면 결함이 늘 때마다 스키마를 바꿔야 하고, 결함 유형 검색·필터가 이 테이블을 탄다 | FR-03 · FR-14 |
| `daily_bead_defect` | 연속 판정 도입 전의 일 누적 결함 이력 | 이전 방식으로 집계한 제품과 최초 검출 판정을 보존한다 | 동일 결함 자동 호출 (11-27) |
| `daily_bead_observation` | 한국 날짜·공정·비드별 제품의 최초 유효 판정과 그 시점의 결함별 연속 횟수 | 정상·결함의 검사 순서와 제품 중복을 구분해 5건 연속일 때 호출한다 | 동일 결함 연속 자동 호출 (11-27) |

### 사람의 대응 — 사람이 채운다

| 테이블 | 무엇을 담는가 | 왜 따로 있어야 하는가 | 근거 |
|---|---|---|---|
| `action_record` | 작업자가 실제로 한 조치. 조치 내용, 바꾼 파라미터의 전후 값, 재검사 결과, 누가 언제 했는지 | 한 판정에 **조치가 여러 번** 달릴 수 있다. 1:N이라 컬럼으로 접을 수 없다 | FR-06 |
| `action_record_translation` | 조치 내용(영어로 저장)의 **언어별 번역** (v1.9) | 조치 1건 × 언어 N개라 컬럼으로 접으면 언어가 늘 때마다 스키마를 바꿔야 한다. 볼 때마다 번역하지 않도록 한 번 만든 것을 다시 쓴다 | 메모 다국어 (10-26) |
| `task` | 결함·보류 판정에 대한 **공정 단위 처리 상태**. 새 알림인지 확인됐는지, 누가 확인했는지, 완료됐는지 | 확인 여부가 개인이 아니라 **공정이 공유하는 상태**다. 판정 상태(`inspection.status`)와 **다른 축**이라 같은 컬럼에 담으면 둘이 섞인다 | FR-24 · B-8.5 |
| `supervisor_call` | 작업자의 수동 호출과 반복 결함 자동 호출, 대상 공정·작업, 관리자의 접수·완료 시간 | 대상 작업 없이도 수동 호출할 수 있고 한 작업에서 서로 다른 결함으로 여러 번 호출할 수 있다 | FR-27 (필수) · 동일 결함 자동 호출 (11-27) |

### 지식·산출물

| 테이블 | 무엇을 담는가 | 왜 따로 있어야 하는가 | 근거 |
|---|---|---|---|
| `knowhow` | 숙련 작업자가 쓴 경험·판단 기준·주의사항. 관련 결함 코드와 검색용 임베딩을 함께 | **핵심 니즈 ①** 이고 RAG의 검색 대상이다. 판정과 수명이 달라 — 판정은 작업마다 생기지만 노하우는 사람이 쓸 때만 생긴다 | FR-07 · FR-09 |
| `knowhow_photo` | 노하우에 **직접 올린 현장 사진**의 경로·종류·크기 (v1.16) | 글 1건에 사진이 여러 장(최대 5)이라 1:N. 파일 자체는 DB 밖(`KNOWHOW_MEDIA_ROOT`) — 종전처럼 `conditions` JSON 에 data URL 로 넣으면 목록마다 사진이 내려와 느리고 DB 가 커진다 | FR-07 · 프론트 요청 (11-05 소민 A3) |
| `notice` | 관리자가 전원에게 올리는 **전체 공지**와 그 언어별 번역, 게시 종료·내린 시각 (v1.10) | 판정·공정과 무관한 방송이라 어디에도 붙지 않는다. 게시 중인 것은 하나지만 지난 공지도 목록에 남아야 해서 행으로 쌓는다 | 프론트 요청 (API_REQUESTS.md 8절, 10-22·10-26) |
| `report` | 보고서 5종(품질 현황·목표 대비 실적·변동점·불량·부적합·부적합 통보서). 교대 인수인계는 11-23 없앴다(예전 행만 남음). 구역별 초안과 사람이 확정한 내용, 인용 근거, 라인·공정 범위와 종류별 입력값 | 기간 단위 산출물이라 판정·조치 어디에도 붙지 않는다. **초안과 확정본을 구분**해야 사람 확정 전인지 알 수 있다 | FR-08 · FR-17 |

### 조직·계정

| 테이블 | 무엇을 담는가 | 왜 따로 있어야 하는가 | 근거 |
|---|---|---|---|
| `process` | 공정 RH · LH, 2행 (v1.17. 판정의 공정은 부품 side 로 자동) | **접근 제어의 최소 단위.** 작업 상세·조치·TASK가 전부 이 단위로 갈린다. 판정 4,040행이 이걸 참조하므로 대리키와 FK가 실제로 쓰인다 | FR-22 · NFR-13 |
| `app_user` | 사번 계정. 비밀번호 해시, 역할(작업자/관리자), 담당 공정 목록 | 기록자 식별과 접근 제어의 주체다. **누가 판단·기록했는지 반드시 남긴다** | FR-15 · FR-20 · FR-22 |
| `user_session` | 로그인 세션 토큰과 만료·폐기 시각 | NFR-12가 **"로그아웃 시 폐기"** 를 요구한다. 상태 없는 토큰으로는 폐기를 구현할 수 없다 | NFR-12 |
| `shift` | 근무자 관리 캘린더의 **근무 예정** — 누가 어느 날 몇 시부터 몇 시까지 무슨 일을 하기로 했는지 (v1.8) | 실제 출퇴근 기록이 아니라 계획이다. 세션·판정과 수명이 달라 따로 둔다. TASK 의 "작업 당시 담당자"를 시각·공정으로 찾는 재료 | 근무자 관리 화면 (S-11) |

### 접은 9개

| v1.0 테이블 | 어디로 | 왜 접어도 되나 |
|---|---|---|
| `batch` | `weld_sample`의 파라미터 7컬럼 + `batch_id` | **`manifest.csv`가 이미 샘플당 1행이고 파라미터가 모든 행에 반복돼 있다.** 테이블로 만들려면 오히려 중복 제거 단계가 필요하다 |
| `sample_media` | `weld_sample`의 경로 3컬럼 | 저장하는 것이 **경로뿐**이라 테이블일 이유가 없었다. 이미지 순서는 배열 순서다. **28,265행 제거** |
| `channel_result` | `inspection`의 `{image,audio,sensor}_score` · `_missing` | 채널이 **3개로 고정**이고 영상 채널은 범위 밖이다. 늘지 않는 것은 행이 아니라 컬럼이다. **12,120행 제거** |
| `severity_judgement` | `inspection`의 `severity_*` 4컬럼 | `inspection`과 **1:1**이었다 |
| `environment_condition` | `inspection`의 `env_*` 4컬럼 | 0/1 관계였다. 화면 S-00·S-06이 **판정 단위로** 환경을 입력하므로 `weld_sample`이 아니라 `inspection`에 붙는 것이 맞다 |
| `knowhow_defect` | `knowhow.defect_codes TEXT[]` | PostgreSQL 배열 + GIN 인덱스면 RAG 1차 필터가 그대로 된다 |
| `report_citation` | `report.citations JSONB` | 보고서 밖에서 인용을 조회할 일이 없다 |
| `line` | `process.line_code` + `CHECK` | **2행짜리 테이블**이었다. `process`만 참조했다 |
| `work_assignment` | `app_user.process_ids BIGINT[]` | 담당이 최대 2~3개고 **사용자 기준으로만 조회**한다. `assigned_at`은 요구사항 어디에도 쓰이지 않는다 |

#### `batch`를 접은 근거

v1.1까지는 "파라미터를 4,040행에 복제하지 않으려면 분리해야 한다"고 적었다.
**틀린 판단이었다.**

| 처음 든 이유 | 실제 |
|---|---|
| 복제 비용이 크다 | 4,040행 × 7컬럼 = 약 240KB. **무시할 수준** |
| 갱신 이상이 생긴다 | Intel 데이터는 **읽기 전용**이다 |
| BR-02 분할 단위라 테이블이 필요하다 | 분할은 `batch_id` **값**으로 한다. 컬럼이면 충분하다 |

결정적인 것은 원본 형태다. `manifest.csv`는 샘플당 1행(4,040행)이고 배치
파라미터가 이미 모든 행에 반복돼 있다. 접는 쪽이 적재 스크립트도 단순하다.

다만 성격은 다르다. **다른 것들은 1:1이나 0/1이었지만 `batch`는 1:N이라 값이
실제로 반복된다.** 읽기 전용에 4,040행이라 무해할 뿐이다.

#### `work_assignment`를 접은 근거

N:N은 보통 연결 테이블로 두지만, 이미 `knowhow.defect_codes`에 배열을 썼다.
**같은 성격을 한쪽은 테이블, 한쪽은 배열로 두는 것이 일관성이 없다.**

- 담당 공정이 **사람당 최대 2~3개**다 (시연 구성 기준)
- 조회 방향이 **사용자 → 공정 한쪽뿐이다.** 근무자 관리 화면도 "등록 근무자와
  담당 라인·공정"이라 사용자 기준이다. 공정 기준 역조회 요구가 없다
- `assigned_at`은 **어느 요구사항에도 쓰이지 않는다.** 담당 변경 이력을
  남기지 않기로 했으므로(로그인 시점 담당으로 결정) 남길 이유가 없다

잃는 것은 참조 무결성이다. 존재하지 않는 `process_id`가 배열에 들어갈 수 있어
애플리케이션에서 막는다. 공정이 6개뿐이라 감당할 수 있는 비용이다.

### 접지 않은 이유

`inspection_defect`·`task`는 합치면 되돌리기 어렵다. 결함을 컬럼으로 펴면
결함이 늘 때마다 스키마를 바꿔야 하고, TASK를 `inspection`에 접으면 B-8.5가
갈라놓은 두 축이 한 컬럼에 섞인다.

**접는 방향은 되돌리기 쉽다.** 컬럼을 테이블로 분리하는 것은 언제든 되지만,
그 반대는 데이터 이관이 필요하다. 그래서 애매한 것은 접는 쪽으로 정했다.

### 팀원 초안과 달라진 것

`db-schema-role-extension-draft.md`가 제안한 6건 중 **3건을 바꿨다.**
스크럼에서 짚어야 할 지점이다.

| 초안 제안 | 결과 |
|---|---|
| `task` 2단계 상태 | **채택.** v1.0의 3단계를 되돌렸다 |
| `app_user.role` 추가 | **채택** |
| `process` 테이블 | **채택** |
| `line` 테이블 | 제거 — 2행짜리다 |
| `user_assignment` 테이블 | `app_user.process_ids` 배열로 |
| `batch.process_id` (nullable) | `inspection.process_id` (NOT NULL)로 — 3.2 참조 |

---

## 3. 논리 설계 (테이블 정의서)

타입은 읽기 쉽도록 표준 SQL로 적었다. PostgreSQL 대응은 7장에 있다.

### 원본 데이터 (3.1)

Intel 데이터셋에서 온 것이다. **서비스가 쓰기를 하지 않는다.**

#### 3.1 `weld_sample` — 용접 샘플

1회 용접 단위. 라벨 부여의 최소 단위다. `manifest.csv`의 한 행이 이 테이블의
한 행이 된다.

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `sample_id` | VARCHAR(128) | N | PK | 원본 `SUBDIRS`. **실측 최대 78자** |
| `batch_id` | VARCHAR(128) | N | | 원본 `DIRECTORY`. **학습·검증·시험 분할의 키** (BR-02). 실측 최대 61자 |
| `category` | VARCHAR(40) | Y | | 원본 `CATEGORY` 라벨. 학습·평가용 |
| `split` | VARCHAR(10) | Y | | `TRAIN` / `VAL` / `TEST`. **배치 단위로 부여** |
| `current_a` | DECIMAL(6,2) | Y | | 전류 설정값 |
| `voltage_v` | DECIMAL(6,2) | Y | | 전압 설정값 |
| `gas_bar` | DECIMAL(5,2) | Y | | 보호가스 설정값 |
| `robot_speed_cpm` | DECIMAL(7,2) | Y | | 로봇 속도 설정값 |
| `weld_type` | VARCHAR(20) | Y | | `FILLET` / `NON_FILLET` |
| `steel_type` | VARCHAR(20) | Y | | `Fe410` / `BSK46` |
| `thickness_mm` | DECIMAL(4,1) | Y | | 판재 두께 |
| `image_paths` | JSON | Y | | 이미지 경로 배열. **순서가 촬영 각도 순번**(0~4) |
| `audio_path` | VARCHAR(500) | Y | | FLAC 경로 |
| `sensor_path` | VARCHAR(500) | Y | | CSV 경로 |
| `created_at` | TIMESTAMP | N | | |

`category`는 **원 데이터의 정답 라벨**이지 시스템의 판정 결과가 아니다.
운영 중 들어오는 샘플에는 값이 없다.

**`batch_id`는 컬럼이지만 BR-02의 기준이다.** 학습·검증·시험 분할은 이 값
단위로만 하고, 분할 후 세 집합의 `batch_id` 교집합이 비어 있는지 확인한다.
교집합이 있으면 그 실험 결과는 폐기한다.

파라미터는 **설정값(setpoint)** 이며 같은 `batch_id` 안에서 동일하다. 실측
시계열은 `sensor_path`의 CSV에 있다.

**미디어를 별도 테이블로 두지 않는다.** 저장하는 것이 경로뿐이고, 이미지가
최대 5장으로 고정이라 배열 한 칸으로 충분하다. 3개 샘플은 이미지가 없어
`image_paths`가 빈 배열이다.

**라인·공정을 여기에 붙이지 않는다.** 이유는 3.2에 있다.

---

### 판정 (3.2~3.3)

모델과 규칙이 산출한다. **LLM이 관여하지 않는다** (AIR-04).

#### 3.2 `inspection` — 판정

이 스키마에서 가장 넓은 테이블이다. **판정 1건에 1:1로 붙는 것을 전부 여기
모았다** — 채널별 점수, 사람의 심각도 판단, 환경 기록.

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `inspection_id` | BIGINT | N | PK | |
| `sample_id` | VARCHAR(128) | N | FK → `weld_sample` | 사진이 속한 샘플 (오디오·센서 결합의 고리) |
| `process_id` | BIGINT | **N** | FK → `process` | **판정이 일어난 공정. 접근 제어의 기준** |
| `status` | VARCHAR(10) | N | | `NORMAL` / `DEFECT` / `HOLD` |
| `threshold` | DECIMAL(4,3) | N | | 적용한 표시 임계값 (기본 0.800) |
| `is_conflict` | BOOLEAN | N | | 채널 판정 불일치 여부 |
| `inspected_at` | TIMESTAMP | N | | |
| `image_no` | SMALLINT | Y | | 단일 사진 판정(스트림 Intel 경로)이면 **판정에 쓴 사진의 순번** — `weld_sample.image_paths` 인덱스(0~4). 세트 판정(`beads` 있음)이나 사진 없음(`image_missing`)이면 NULL |
| `beads` | JSONB | Y | | **세트 판정의 비드별 결과** (v1.13, 10-28 결정) — `[{bead_no 1~5, image_no, status, image_score, defects:[{defect_code, probability, is_over_threshold}]}]`. 세트 `status` 는 하나라도 DEFECT → DEFECT, 아니면 하나라도 HOLD → HOLD, 아니면 NORMAL. `image_score` 는 비드 최대, `inspection_defect` 는 코드별 비드 최대 확률 |
| `image_score` | DECIMAL(5,4) | Y | | 이미지 채널 이상 점수 (그 1장의 1 − P(Good)) |
| `image_missing` | BOOLEAN | N | | 이미지 결측 여부 |
| `audio_score` | DECIMAL(5,4) | Y | | 오디오 채널 이상 점수 |
| `audio_missing` | BOOLEAN | N | | 오디오 결측 여부 |
| `sensor_score` | DECIMAL(5,4) | Y | | 센서 채널 이상 점수 |
| `sensor_missing` | BOOLEAN | N | | 센서 결측 여부 |
| `severity_grade` | VARCHAR(20) | Y | | `USE_AS_IS` / `REPAIR` / `REJECT` |
| `severity_by` | BIGINT | Y | FK → `app_user` | 심각도 판정자 |
| `severity_at` | TIMESTAMP | Y | | |
| `severity_note` | TEXT | Y | | |
| `env_conditions` | JSON | Y | | 작업 환경 항목 |
| `env_note` | TEXT | Y | | 그에 따른 작업 결과 |
| `env_by` | BIGINT | Y | FK → `app_user` | 환경 기록자 |
| `env_at` | TIMESTAMP | Y | | |

`status`는 **판정 통합 구성요소가 규칙으로 산출한다.** 채널 불일치나 결측이면
`HOLD`가 되고 `is_conflict`가 참이 된다.

**심각도는 시스템이 채우지 않는다** (FR-04 · AIR-06). `severity_grade`가 NULL이면
아직 사람이 판단하지 않은 것이다.

##### 채널을 컬럼으로 두는 이유

v1.0은 `channel_result` 테이블에 판정당 3행을 쌓았다. **채널이
`IMAGE`·`AUDIO`·`SENSOR` 3개로 고정이고 영상 채널은 범위 밖으로 명시돼
있다.** 늘지 않는 것을 행으로 두면 조인만 늘고 얻는 것이 없다.

**값을 합치는 것이 아니다.** 세 점수를 각각 보존하므로 화면 S-04의 채널 병렬
표시와 불일치 판단은 그대로 된다 (A-7 ③).

##### 라인·공정을 `weld_sample`이 아니라 여기에 두는 이유

| 이유 | 내용 |
|---|---|
| **BR-02와 축이 섞인다** | `batch_id`는 학습·검증·시험 **분할의 키**다. 같은 테이블에 운영 개념을 붙이면 "공정별로 분할하자"는 잘못된 선택지가 열린다 |
| **접근 제어가 걸리는 지점이 다르다** | FR-22는 담당 **작업**에 제한을 건다. 작업은 판정이다 |
| **화면이 판정 단위로 요구한다** | S-03 필수 표시 항목이 `작업 ID, 라인·공정`이고, FR-15는 "조치 기록에 **대상 작업의** 라인·공정을 연결"이다 |
| **nullable이면 권한 구멍이다** | `process_id`가 NULL이면 모두에게 보이거나 아무에게도 안 보인다. NOT NULL이면 이 분기가 없다 |
| **시연 구성이 자유롭다** | 샘플에 붙이면 한 배치의 약 20샘플이 전부 같은 공정에 묶인다 |

##### 판정 단위는 사진 1장이다 — 5장 평균을 하지 않는다 (v1.6 · 2026-09-29)

현장에는 샘플(용접부)당 **카메라 1대**가 붙는다. 그래서 서비스 입력 단위는 사진 1장이고,
Intel 샘플의 각도별 5장은 **각각 별개의 판정**으로 흘린다 (스트림 시뮬레이션도 사진
단위로 돈다). `inspection.image_no` 가 어느 장인지 가리키고, `inspection_defect.probability`
는 그 1장의 확률 그대로다. 표시 임계값은 그 값에 건다.

1. **현장 입력이 1장이다.** 5장 평균은 시연 데이터에만 있는 구조라 현장에서 재현되지 않는다.
2. **정의서 v2.3 B-6 과 같아진다.** B-6 은 평가 단위를 "이미지 1장"으로 두고 근거를
   "서비스 입력 단위가 1장"이라 적었다. v1.5 까지는 이 근거가 틀렸다고 봤는데, 카메라 1대
   결정으로 B-6 이 맞게 됐다. 실험 채점 단위와 서비스 판정 단위가 같다.
3. **채널 결합은 `sample_id` 로 잇는다.** 오디오·센서는 샘플당 1개이므로 2차에서 사진
   판정에 같은 샘플의 오디오·센서 점수를 붙인다. 결합 지점은 사진이 아니라 샘플이다.

**버린 것:** v1.0~v1.5 의 "5장 산술평균" (실험 3 에서 macro F1 +0.006 — 촬영 변동의 잡음
상쇄였고 용락·복합에는 이득이 없었다). 평균이 필요해지면 `image_no` 로 같은 샘플의 판정을
묶어 사후 집계하면 되므로 스키마는 안 바꿔도 된다.

#### 3.3 `inspection_defect` — 결함 확률 (다중 라벨)

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `inspection_id` | BIGINT | N | PK, FK → `inspection` | |
| `defect_code` | CHAR(3) | N | PK | `C01`~`C11` (4장). `CHECK` 제약 |
| `probability` | DECIMAL(5,4) | N | | 그 사진 1장의 확률 (0~1). 복합 폴더 확률은 두 라벨에 더한 값 |
| `is_over_threshold` | BOOLEAN | N | | 표시 임계값 초과 여부 |

**결함 11종의 확률을 모두 저장한다.** 임계값 미만도 저장하는 이유는, 나중에
임계값을 바꿔 재판정할 때 모델을 다시 돌리지 않기 위해서다.

정상(Good)은 행이 없는 것이 아니라 **모든 행의 `is_over_threshold`가 거짓**인
상태다. 정상에는 출력 헤드가 없다 (A-1-1).

**복합 결함은 두 행이 동시에 참이 된다.** 기공+과용입 샘플은 `C01`과 `C06`이
함께 임계를 넘는다. 별도 클래스를 두지 않는다 (A-1-1).

**이 테이블만은 접지 않는다.** 결함을 컬럼으로 펴면 결함이 늘 때마다 스키마를
바꿔야 하고, FR-14의 결함 유형 검색·필터가 이 테이블을 탄다.

---

### 사람의 대응 (3.4~3.6)

**시스템이 자동으로 채우지 않는다.** 사람이 판단하고 기록한 것만 들어간다.

#### 3.4 `action_record` — 조치·재검사

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `action_id` | BIGINT | N | PK | |
| `inspection_id` | BIGINT | N | FK → `inspection` | |
| `content` | TEXT | N | | 조치 내용. **영어로 번역해 저장** (v1.19. v1.14~v1.17 기간 기록은 쓴 언어 그대로). `[판정:…]` 같은 화면 표시는 그대로 둔다 |
| `source_language` | VARCHAR(5) | Y | | 작업자가 쓴(말한) 언어 `ko`·`en`·`id`·`th` (v1.9). NULL 이면 다국어 도입 전 기록 |
| `content_language` | VARCHAR(5) | Y | | `content` 가 실제로 어떤 언어인지 (v1.14). 새 기록은 `'en'`(v1.19), v1.14~v1.17 기간 기록은 쓴 언어, v1.14 이전 기록은 `'en'`(따라잡기 SQL). NULL 이면 언어를 모르는 기록 — 번역 없이 원문 |
| `param_before` | JSON | Y | | 변경 전 파라미터 |
| `param_after` | JSON | Y | | 변경 후 파라미터 |
| `result_status` | VARCHAR(20) | Y | | 재검사 결과. `NORMAL` / `PARTIAL_IMPROVED` / `SAME` / `OTHER_DEFECT` (4장) |
| `performed_by` | BIGINT | N | FK → `app_user` | |
| `performed_at` | TIMESTAMP | N | | |

파라미터 전후 값을 JSON으로 둔 이유는 **바꾼 항목만 담기 위해서**다. 전류만
바꿨는데 4개 컬럼을 모두 채우면 무엇을 바꿨는지 알 수 없다.

**조치 문장을 자동 생성하지 않는다** (FR-06, US-08).

**재검사는 새 판정을 만들지 않는다.** 재검사는 사람이 눈으로 하는 것이라 모델
판정이 아니고, 새 `inspection`을 만들면 통계가 이중 계상된다. `result_status`로만
남긴다.

`performed_by`는 **담당이 바뀌어도 보존된다** (FR-15, US-17).

##### 메모 다국어 — 영어로 저장하고 보는 사람 언어로 볼 때 번역한다 (v1.9 · 2026-10-26 → v1.19 · 2026-11-16)

외국인 작업자가 모국어로 남긴 메모를 관리자와 다음 교대 작업자가 각자 언어로 읽게 한다.

- **저장**: 조치 API 가 `content` 를 **영어로 번역해** 저장하고 `content_language='en'`, `source_language` 에 작업자 언어를 남긴다. 영어로 못 바꾸면 저장하지 않는다(OpenAI 오류 502, 키 없음 503). 다른 언어를 미리 만들지는 않는다. (11-16 팀 회의. v1.14~v1.17 은 쓴 언어 그대로 저장했다.)
- **표시**: 판정 조회의 `actions[].content` 는 보는 사람 계정 언어가 `content_language` 와 같으면 저장된 글, 다르면 그 언어로 번역한 문장이다. 번역은 처음 볼 때 만들어 `action_record_translation` 에 남겨 다시 쓴다. 번역이 안 되면 저장된 글을 그대로 보여 준다.
- **번역 지시문**: 용접 현장 글이라는 것 + 글 종류(메모·공지·현장 지식) + 용어집(ko·en·id·th). 지시문·모델을 바꾸면 `action_record_translation` 을 비운다.
- **표시 문자열은 번역하지 않는다** — `[판정:결함]`·`[변경 사유]`·`(메모 없음)`. 화면이 이걸로 판정을 읽어 낸다.

#### 3.4-1 `action_record_translation` — 조치 번역 (v1.9 · 2026-10-26)

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `action_id` | BIGINT | N | PK, FK → `action_record` (조치를 지우면 같이 지워진다) | |
| `language` | VARCHAR(5) | N | PK | 보는 사람 언어 `ko`·`en`·`id`·`th` 중 `content_language` 가 아닌 것 |
| `content` | TEXT | N | | 그 언어로 번역한 조치 내용 |
| `created_at` | TIMESTAMP | N | | |

그 언어로 처음 볼 때 만든다(미리 만들지 않는다). 번역 지시문·모델을 바꾸면 이 테이블만 비우면 된다.

#### 3.5 `task` — 공정 단위 TASK

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `task_id` | BIGINT | N | PK | |
| `inspection_id` | BIGINT | N | FK → `inspection`, UNIQUE | 판정 1건당 최대 1개 |
| `status` | VARCHAR(20) | N | | `NEW` / `ACKNOWLEDGED` |
| `acknowledged_by` | BIGINT | Y | FK → `app_user` | 확인자 |
| `acknowledged_at` | TIMESTAMP | Y | | 확인 시각 |
| `ack_source` | VARCHAR(20) | Y | | `EXPLICIT` / `ACTION_SAVED` |
| `completed_by` | BIGINT | Y | FK → `app_user` | 완료 버튼을 누른 작업자 |
| `completed_at` | TIMESTAMP | Y | | 완료 시각. **NULL이면 미처리** |
| `created_at` | TIMESTAMP | N | | |

**TASK는 `inspection.status`가 `DEFECT` 또는 `HOLD`일 때만 만든다.** `NORMAL`은
만들지 않는다 (FR-24).

##### 세 축을 섞지 않는다

`REQUIREMENTS_v2.md` B-8.5가 상태를 세 축으로 나눈다. 이 표가 이 테이블을
`inspection`에 접지 않은 근거다.

| 축 | 값 | 어디서 관리하나 |
|---|---|---|
| 판정 상태 | 정상 · 결함 · 판단 보류 | `inspection.status` |
| **TASK 확인 상태** | **새 알림 또는 확인 처리 (2값)** | **`task.status`** |
| 실제 조치·완료 | 수행한 조치와 완료 여부 | `action_record` · `task.completed_at` |

##### 상태 전이

- `NEW` — 생성 직후. **열람만으로는 풀리지 않는다** (B-8.5).
- `NEW → ACKNOWLEDGED` — 두 경로뿐이다 (FR-24).
  - 확인 스위치 조작 → `ack_source = EXPLICIT`
  - 조치 기록 **저장 성공** → `ack_source = ACTION_SAVED`
- **역방향 전이는 없다.** 확인 기록은 보존하고 되돌려 새 알림으로 만들 수 없다.
  저장에 실패하면 `NEW`를 유지하고, 이미 확인된 TASK를 `NEW`로 되돌리지도
  않는다 (US-08 예외).
- 확인 상태는 **공정 단위로 공유한다.**

##### 완료와 미처리

**완료 기준은 작업자가 완료 버튼을 누르는 것이다.** `completed_at`이 그 시각이고
**NULL이면 미처리**다. 확인만 하고 조치가 남은 작업은
`status = ACKNOWLEDGED` 이면서 `completed_at IS NULL`이며, 이 조건이 그대로
미처리 작업 목록이 된다 (FR-25 교대 승계, 6장 질의).

**교대 인계용 별도 테이블은 두지 않는다.** 위 조건으로 구해지고, 교대는
로그아웃·로그인이라 따로 남길 상태가 없다.

##### 공정을 여기 두지 않는 이유

`inspection.process_id`가 있으므로 `task.process_id`는 파생값이다. 공정 단위
질의는 `inspection` 한 번 조인으로 끝난다.

#### 3.6 `supervisor_call` — 관리자 호출

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `call_id` | BIGINT | N | PK | |
| `requested_by` | BIGINT | Y | FK → `app_user` | 수동 호출의 요청자. 자동 호출이면 NULL |
| `bead_no` | SMALLINT | Y | | 자동 호출을 발생시킨 비드 번호 |
| `defect_code` | VARCHAR(3) | Y | | 자동 호출을 발생시킨 결함 코드 |
| `inspection_id` | BIGINT | Y | FK → `inspection` | 대상 작업 |
| `process_id` | BIGINT | N | FK → `process` | 공정(RH·LH) 식별 |
| `requested_at` | TIMESTAMP | N | | |
| `seen_at` | TIMESTAMP | Y | | 관리자 확인 시각 |
| `completed_by` | BIGINT | Y | FK → `app_user` | 처리 완료한 관리자 (v1.7) |
| `completed_at` | TIMESTAMP | Y | | 처리 완료 시각 (v1.7). 확인(`seen_at`) 뒤에만 찍힌다 |

호출의 상태는 요청 → 확인 → 완료 세 단계이고, 화면(최종 HTML v4-3)의 호출 패널과 같다.
확인 전에 완료할 수 없다 — API 가 409 로 막는다 (v1.7, 10-13).

분석 결과 알림과 **별도 기능**이다. 호출용 세 번째 알림음을 두지 않는다
(FR-27, USER_SCENARIOS_v2). 호출만으로 TASK가 확인 처리되거나 조치 완료로
바뀌지 않는다 (US-10).

`inspection_id`가 nullable이라 `process_id`를 따로 둔다. 대상 작업 없이
호출하는 경우에도 요청자의 라인·공정을 식별할 수 있어야 한다.

`daily_bead_defect`의 기본 키는 한국 날짜(`work_date`), `process_id`, `bead_no`,
`defect_code`, `sample_id`다. `inspection_id`는 그 제품의 결함을 처음 센 판정을 가리킨다.
`daily_bead_observation`은 한국 날짜·공정·비드·제품별 첫 유효 판정을 한 번 저장한다.
같은 공정의 판정 저장 순서는 공정 행 잠금으로 직렬화한다. 비드별 직전 관측에서 이어진 결함만
연속 횟수를 올린다. 정상은 빈 횟수 맵을 기록하고, 보류·사진 누락은 직전 관측을 유지한다.
서로 다른 제품에서 같은 결함이 연속 5·10·15번째에 이르면 그 판정의 트랜잭션에서 호출을 생성한다.
자동 호출의 사유는 서버가 `동일 결함 5건 발생`으로 표시한다.

---

### 지식·산출물 (3.7~3.8)

#### 3.7 `knowhow` — 노하우

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `knowhow_id` | BIGINT | N | PK | |
| `author_id` | BIGINT | N | FK → `app_user` | |
| `title` | VARCHAR(200) | Y | | |
| `content` | TEXT | N | | |
| `conditions` | JSON | Y | | 관련 작업 조건 |
| `defect_codes` | TEXT[] | Y | | 관련 결함 `C01`~`C11`. **RAG 1차 필터** |
| `embedding` | vector(768) | Y | | pgvector. **v1.15 부터 채운다** — 등록·수정 때 `intfloat/multilingual-e5-base`(제목·본문·조건 글칸·결함 이름). 모델이 없으면 NULL 이고 검색은 1차 필터만 |
| `created_at` | TIMESTAMP | N | | |
| `source_language` | VARCHAR(5) | N | | 원문 언어 = 작성자 계정 언어(`app_user.language`), 기본 `ko` (v1.11). 관리자가 고쳐도 바뀌지 않는다 |
| `translations` | JSONB | N | | 언어 코드 → `{title, content, situation, judgment, caution, other}` 번역. `notice.translations` 와 같은 방식으로 저장 때 외부 번역 API 로 만들고, 실패한 칸은 키를 넣지 않는다. 기본 `{}` (v1.11) |

**임베딩을 같은 DB에 둔다.** DBMS를 PostgreSQL + pgvector로 정하면서 별도 벡터
저장소가 없어졌다.

RAG는 1차로 `defect_codes`로 좁히고 2차로 벡터 유사도를 본다 (A-9).

```sql
-- 용락 관련 노하우
WHERE defect_codes @> ARRAY['C08']
```

##### 임베딩 모델 — `intfloat/multilingual-e5-base` (768차원)

| 이유 | 내용 |
|---|---|
| 용도가 맞다 | e5 계열은 **검색(retrieval)** 목적으로 학습됐다. 한국어 STS 모델은 문장 유사도용이라 검색에는 e5가 낫다 |
| 한국어를 다룬다 | 노하우는 현장 작업자가 한국어로 쓴다 |
| 외부로 나가지 않는다 | 로컬 실행이라 비용 0이고 회사 내부 지식이 밖으로 안 나간다 |
| CPU로 충분하다 | 노하우가 수십~수백 건 규모다 (NFR-11) |
| 차원이 적당하다 | 768은 pgvector에 부담이 없다 |

e5 계열은 입력에 접두사 규칙이 있다 — 저장할 때 `passage: `, 검색할 때
`query: `. **빠뜨리면 성능이 조용히 떨어진다.**

#### 3.7-1 `knowhow_photo` — 노하우에 직접 올린 사진 (v1.16 · 2026-11-06)

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `photo_id` | BIGINT | N | PK | |
| `knowhow_id` | BIGINT | N | FK → `knowhow` **ON DELETE CASCADE** | 글을 지우면 사진 행도 같이. 파일은 API 가 지운다 |
| `rel_path` | VARCHAR(80) | N | | `KNOWHOW_MEDIA_ROOT` 기준 상대 경로 `<knowhow_id>/<무작위 16자>.jpg\|png`. **파일은 DB 에 없다** — 샘플 사진과 같은 "경로만 저장" 원칙 |
| `content_type` | VARCHAR(20) | N | | `image/jpeg` · `image/png`. 헤더가 아니라 파일 머리 바이트로 정한다 |
| `size_bytes` | BIGINT | N | | 장당 5MB 이하 (API 가 막는다) |
| `created_at` | TIMESTAMP | N | | 올린 순서가 화면 순서 |

글당 **최대 5장**은 API 가 센다(DB 제약 없음). 종전 `knowhow.conditions.photos`(data URL 문자열 JSON)는
프론트가 이 테이블로 옮기면 더 쓰지 않는다 — 옛 글의 값은 그대로 남지만 서버는 읽지 않는다.

#### 3.8 `report` — 보고서

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `report_id` | BIGINT | N | PK | |
| `report_type` | VARCHAR(20) | N | | `QUALITY` / `PERFORMANCE` / `CHANGE` / `NONCONFORMANCE` / `NOTICE` / `HANDOVER` (v1.8, 4장). `HANDOVER` 는 11-23 없앤 인수인계의 예전 행만 — 새로 만들지 않고 API 가 감춘다 (v1.22) |
| `period_from` | DATE | Y | | 기간 선택 집계 (POS 방식). 발생 건·변동점 보고서는 대상 판정의 양끝 날짜 |
| `period_to` | DATE | Y | | |
| `process_id` | BIGINT | Y | FK → `process` | 공정(RH·LH) 범위. 비어 있으면 전체 (v1.8) |
| `params` | JSON | Y | | 종류별 입력값 — 목표 불량률 `target_rate`, 변경 시점·내용 `change_at`·`change_note`, 대상·대표 판정 `inspection_ids` (v1.8) |
| `draft_content` | TEXT | N | | 초안 전문. 구역을 이은 것이고 LLM 키가 있으면 문장만 다듬는다 |
| `sections` | JSON | Y | | 구역별 초안 `[{title, text, evidence: [inspection_id]}]` — 최종 HTML 의 구역 구성과 같다 (v1.8) |
| `final_content` | TEXT | Y | | 사람이 확정한 내용 |
| `citations` | JSON | Y | | 인용 근거 배열 — `{source_type, source_id, inspection_id?}` |
| `confirmed_by` | BIGINT | Y | FK → `app_user` | |
| `confirmed_at` | TIMESTAMP | Y | | |
| `created_at` | TIMESTAMP | N | | |

**`confirmed_at`이 비어 있으면 초안이다.** 사람이 확인하기 전까지 확정되지
않는다 (FR-08).

`citations`는 **근거 없는 답변을 차단하기 위한 것이다** (AIR-05).

보고서 5종의 구역 제목과 문장은 최종 HTML(`reference-v43.html` 의 `buildSections`)을 따른다
(v1.8, 10-21). 수치는 전부 DB 집계이고 판정 기준은 모델 판정(`inspection.status`)이다 —
HTML 도 같은 기준으로 센다. 확정(`confirmed_at`) 뒤에는 초안을 고칠 수 없다 (API 가 409).

---

### 조직·계정 (3.9~3.11)

#### 3.8-1 `notice` — 전체 공지 (v1.10 · 2026-10-28)

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `notice_id` | BIGINT | N | PK | |
| `content` | VARCHAR(500) | N | | 원문 (쓴 사람 계정 언어) |
| `source_language` | VARCHAR(5) | N | | 원문 언어 (`app_user.language`) |
| `translations` | JSONB | N | | 언어 코드 → 번역문. 저장 때 외부 번역 API 로 만들고 실패한 언어는 `""`. 언어가 늘어도 스키마를 안 바꾸려고 JSON |
| `created_by` | BIGINT | N | FK → `app_user` | 올린 관리자 |
| `created_at` | TIMESTAMP | N | | |
| `ends_at` | TIMESTAMP | Y | | 게시 종료 예정. NULL 이면 무기한 |
| `closed_at` | TIMESTAMP | Y | | 관리자가 내린(또는 새 공지에 밀려 내려간) 시각 |

**게시 중 = `closed_at IS NULL AND (ends_at IS NULL OR ends_at > now())`.** 게시 중인 공지는
하나만 — 새로 올리면 게시 중이던 행의 `closed_at` 을 그 시각으로 채운다. 읽음 기록은 두지 않는다.

#### 3.9 `process` — 공정 (v1.17 · 2026-11-10: RH · LH 2행)

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `process_id` | BIGINT | N | PK | **1 = RH · 2 = LH 로 고정** (seed.py · migrate_rhlh.py). 프론트가 이 값을 그대로 쓴다 |
| `code` | VARCHAR(2) | N | UNIQUE · `CHECK (code IN ('RH','LH'))` | 공정 코드 = 부품 좌우 |
| `name` | VARCHAR(50) | Y | | 표시명 (기본 code 와 같음) |

**작업 상세·조치·TASK·통계 접근 제어의 최소 단위다.** 실제 공장의 공정은 좌(LH)·우(RH)
둘뿐이다 (소민 11-06 결정, `frontend/API_REQUESTS.md` 14절). 작업자는 둘 중 하나를 담당하고
(`app_user.process_ids` 길이 1, API 가 검증), 관리자는 전체(빈 배열)다.

**판정의 공정은 사람이 고르지 않는다.** 현장 샘플(`weld_sample.sample_id = 'field/<part_no>'`)의
부품 side 를 `backend/app/services/part_side.csv`(김대호 그룹표 `part_groups_v8.csv` 의 `side` 열,
`services/part_side.py`)에서 찾아 그 공정에 넣는다. 표에 없는 부품은 판정을 거부한다(422). side 가
없는 Intel 샘플만 요청의 `process_id` 를 쓴다.

**라인은 없다 (v1.16 → v1.17).** v1.16 까지는 `line_code A/B × process_no 1~3` 6행이었고 통계만
라인 범위를 따로 썼다. 공정이 둘뿐이라 통계 범위 = 공정 범위가 됐고 `line_code`·`process_no` 와
관련 API 파라미터(`/api/stats`·`/api/inspections` 의 `line_code`)를 전부 없앴다. 기존 DB 는
`python scripts/migrate_rhlh.py`(멱등)로 옮긴다 — 판정은 부품 side 로, Intel 판정·호출·보고서는
옛 라인 A → RH · B → LH 로, 시드 작업자 담당은 11-06 확정(RH = 20240001·20240002, LH = 20240003·20240004).

#### 3.10 `app_user` — 사용자

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `user_id` | BIGINT | N | PK | |
| `login_id` | VARCHAR(50) | N | UNIQUE | **회사가 발급한 사번** |
| `password_hash` | VARCHAR(255) | N | | **평문 저장 금지** (NFR-12) |
| `name` | VARCHAR(50) | N | | |
| `org` | VARCHAR(100) | Y | | 소속 |
| `role` | VARCHAR(20) | N | | `WORKER` / `MANAGER`. **접근 제어에 쓴다** |
| `process_ids` | BIGINT[] | Y | | **담당 공정 목록.** `MANAGER`는 비어 있어도 된다 |
| `language` | VARCHAR(5) | N | | 계정 언어 `ko`·`en`·`id`·`th`, 기본 `ko` (v1.9). 음성 메모를 이 언어로 듣고, 조치 메모를 이 언어로 보여 준다. 관리자가 계정 발급·수정 때 정하고 본인도 허용 언어 안에서 바꾼다 |
| `allowed_languages` | VARCHAR(5)[] | N | | 관리자가 정한 **허용 언어** 목록, 기본 `{ko}` (v1.10). `language` 는 이 안에 있어야 한다 — 배열이라 제약이 없어 API 가 검증한다 |
| `created_at` | TIMESTAMP | N | | |

공개 회원가입이 없으므로 계정은 사전 등록한다 (FR-21). 계정 발급·비밀번호
초기화·사용 중지 화면은 범위 밖이다.

##### 담당 공정을 배열로 두는 이유

**한 작업자가 여러 공정을 담당한다** (FR-21·26). 보통은 연결 테이블을 두지만
여기서는 배열로 둔다.

- 담당이 **사람당 최대 2~3개**다
- 조회 방향이 **사용자 → 공정 한쪽뿐이다.** 근무자 관리 화면도 사용자 기준이다
- 배정 시각 같은 부가 속성이 **요구사항에 없다.** 담당 변경 이력을 남기지
  않기로 했으므로(로그인 시점 담당으로 결정) 남길 이유가 없다
- `knowhow.defect_codes`도 같은 방식이다. **같은 성격을 다르게 두지 않는다**

잃는 것은 참조 무결성이다. 존재하지 않는 `process_id`가 들어갈 수 있어
애플리케이션에서 막는다.

**관리자가 편집할 수 있다** (FR-26). 근무자 관리 화면에서 이 배열을 바꾼다.

**근무 중에 담당이 바뀌면 그 세션에는 반영되지 않는다.** 접근 범위를 로그인
시점에 확정하기 때문이다. 재로그인해야 새 범위가 적용된다.

#### 3.11 `user_session` — 로그인 세션

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `session_id` | VARCHAR(64) | N | PK | 난수 토큰 |
| `user_id` | BIGINT | N | FK → `app_user` | |
| `process_ids` | BIGINT[] | Y | | **로그인 시점의 담당 공정.** 접근 제어는 이 값을 쓴다 |
| `issued_at` | TIMESTAMP | N | | |
| `expires_at` | TIMESTAMP | N | | 만료 시각 |
| `revoked_at` | TIMESTAMP | Y | | 로그아웃 시각 |
| `read_only` | BOOLEAN | N | | 읽기 전용 접속 링크로 만든 세션 (v1.21). 기본 `false`. `true` 면 조회만 되고 바꾸는 요청은 403 |

NFR-12가 **"세션은 만료 시간을 두며 로그아웃 시 폐기"** 를 요구한다. JWT로 하면
로그아웃 폐기를 위해 별도 차단 목록이 필요해 더 복잡해지므로 **서버 세션을
테이블로 둔다.**

세션이 만들어질 때 그 사용자의 `process_ids`를 확정해 `user_session.process_ids`에
싣는다 (3.10 참조). 요청마다 `app_user`를 다시 읽지 않는다 — 그래야 "근무 중 담당이
바뀌면 재로그인해야 반영된다"가 실제로 성립한다. 라인 범위는 이 공정 목록에서
`process.line_code`로 유도한다.

**읽기 전용 세션 (v1.21 · 2026-11-17).** 발표 때 청중이 QR 로 들어와 화면을 보되 바꾸지 못하게, 접속 링크
(`GET /api/auth/view/<키>`)가 비밀번호 없이 `read_only = true` 인 세션을 만든다. 계정이 아니라 **세션**에 표시를 둔
것은 보여 줄 계정(관리자)을 따로 만들지 않고 같은 계정의 화면을 그대로 보여 주기 위해서다 — 근무자 관리 표에
참관용 계정이 끼지 않는다. 사번 로그인으로 만든 세션은 항상 `false` 다.

#### 3.12 `shift` — 근무 예정 (v1.8 · 2026-10-21)

| 컬럼 | 타입 | NULL | 키 | 설명 |
|---|---|---|---|---|
| `shift_id` | BIGINT | N | PK | |
| `user_id` | BIGINT | N | FK → `app_user` | 근무자 |
| `date` | DATE | N | | 근무일 (현장 날짜) |
| `start` | TIME | N | | 출근 예정 |
| `end` | TIME | N | | 퇴근 예정. `overnight` 면 다음 날 시각 |
| `overnight` | BOOLEAN | N | | 야간 근무 (최종 HTML 의 야간 체크) |
| `task` | VARCHAR(60) | N | | 담당 업무 |
| `created_at` | TIMESTAMP | N | | |

근무자 관리 화면의 캘린더가 쓰는 **계획**이다. 실제 출퇴근 기록이 아니다. 관리자만
등록·삭제하고 작업자는 본인 것만 본다. 시간 규칙은 HTML 과 같다 — 주간은 퇴근 > 출근,
야간은 퇴근 ≤ 출근. **같은 사람의 [출근, 퇴근) 구간이 겹치면 API 가 409 로 막는다** —
전날 야간 근무가 당일 아침까지 이어지는 경우까지 본다. DB 제약으로는 못 건다.

---

## 4. 코드 정의서

값이 고정된 항목이다. **코드·DB·화면이 같은 문자열을 쓴다.**

### 판정 상태 (`inspection.status`)

| 코드 | 의미 |
|---|---|
| `NORMAL` | 정상 — 결함 확률이 모두 임계값 미만 |
| `DEFECT` | 결함 — 하나 이상이 임계값 이상 |
| `HOLD` | 판단 보류 — 채널 불일치 또는 데이터 결측 |

`DEFECT`와 `HOLD`는 **같은 주의 알림음**을 쓰고 둘 다 TASK를 만든다. 소리로
구분하지 않고 화면에서 구분한다. `NORMAL`은 차분한 통과음이고 TASK가 없다.

### 사용자 역할 (`app_user.role`)

| 코드 | 의미 | 범위 |
|---|---|---|
| `WORKER` | 작업자 | `process_ids`의 공정만. 메인은 S-03 분석 결과 |
| `MANAGER` | 관리자 | 전 라인·전 공정. 메인은 S-01 통계. 자동 분석 알림음은 받지 않는다 |

### 심각도 등급 (`inspection.severity_grade`)

| 코드 | 의미 |
|---|---|
| `USE_AS_IS` | 그대로 사용 |
| `REPAIR` | 고치기 |
| `REJECT` | 폐기 |

### TASK 확인 상태 (`task.status`)

| 코드 | 의미 |
|---|---|
| `NEW` | 새 알림. **열람해도 풀리지 않는다** |
| `ACKNOWLEDGED` | 확인 처리됨. **조치 완료가 아니다** |

`NEW`는 요구사항의 "새 알림"을 그대로 옮긴 것이다 (FR-24 "새 알림 해제").

### TASK 확인 경로 (`task.ack_source`)

| 코드 | 의미 |
|---|---|
| `EXPLICIT` | 사용자가 확인 스위치를 조작 |
| `ACTION_SAVED` | 조치 기록 저장에 성공 |

### 재검사 결과 (`action_record.result_status`)

FR-06 수용 기준의 **"재검사 상태(정상/부분개선/동일/다른불량 등)"** 를 코드로
옮긴 것이다.

| 코드 | 의미 |
|---|---|
| `NORMAL` | 정상 — 조치로 해결됐다 |
| `PARTIAL_IMPROVED` | 부분 개선 — 나아졌지만 남았다 |
| `SAME` | 동일 — 달라지지 않았다 |
| `OTHER_DEFECT` | 다른 불량 — 조치 후 다른 결함이 나왔다 |

`NULL`은 재검사를 아직 안 한 것이다. 조치만 기록하고 재검사는 나중에 할 수 있다.

> 원문이 **"등"** 으로 끝나 열린 목록이다. 네 개로 닫아도 되는지 확인이
> 필요하다. 다만 다른 코드 컬럼이 전부 `CHECK` 제약을 갖는데 여기만 비워 두면
> 오타가 조용히 들어간다. **닫아 두고, 값이 더 필요하면 그때 늘린다.**

### 결함 코드 (`defect_code`, `knowhow.defect_codes`)

| 코드 | 표기명 | 한글 |
|---|---|---|
| `C01` | Porosity | 기공 |
| `C02` | Spatter | 스패터 |
| `C03` | Undercut | 언더컷 |
| `C04` | Overlap | 오버랩 |
| `C05` | Excessive_Convexity | 과볼록 |
| `C06` | Excessive_Penetration | 과용입 |
| `C07` | Lack_of_Fusion | 융합 불량 |
| `C08` | Burnthrough | 용락 |
| `C09` | Crater_Cracks | 크레이터 균열 |
| `C10` | Missing_Weld | 작업 누락 |
| `C11` | Off_Weld | 편용접 |

**`C10`·`C11`은 2026-10-30 팀 결정으로 추가했다.** 현장 비드 분류 모델(10-30 팀장 확정 시연 모델, 8클래스)에 있고 Intel 코드표에는 없던 두 클래스(`missing` 작업 누락 · `offweld` 편용접)다. 현장 모델의 나머지 클래스는 기존 코드로 간다 — `porosity`→`C01` · `overlap`→`C04` · `overconvex`→`C05` · `burnthrough`→`C08` · `crack`→`C09` (`backend/app/services/judgement.py` `CLASS_ALIASES`). Intel 모델은 `C10`·`C11` 자리에 0 을 둔다. **주의: 옛 코드표(09-28 이전)의 `C10`=Crater_Cracks 와는 다른 코드다** — 9/27 이전 자료의 `C10`은 크레이터 균열(현 `C09`)이다.

**변형(Warping)은 2026-09-23 팀 결정으로 제거했다.** 세 채널 모두 검출하지 못하는 기하학적 변형이라(이미지 F1 0.81 · 오디오 AUC 0.82 · 센서 0.76) 3D 형상 측정이 필요하다. 옛 코드표(v1.3 이전)의 `C09`=Warping·`C10`=Crater_Cracks는 **2026-09-28에 `C09`=Crater_Cracks로 당겼다.** 옛 코드로 적힌 자료(9/27 이전 보고서·화면 목)는 이 표로 다시 읽는다.

`C00`(Good)은 **출력 헤드가 없으므로 `inspection_defect`에 나타나지 않는다.**

### 그 밖

- 공정 코드 (`process.code`) — `RH` · `LH` (v1.17. 라인 `A`·`B` 는 폐지)
- 보고서 유형 (`report_type`) — `QUALITY`(품질 현황) · `PERFORMANCE`(품질 목표 대비 실적) · `CHANGE`(변동점 관리) · `NONCONFORMANCE`(불량·부적합) · `NOTICE`(부적합 통보서) · `HANDOVER`(인수인계, 11-23 없앰 — 예전 행만). 앞 다섯이 최종 HTML 의 보고서 5종 (v1.8)
- 인용 출처 (`report.citations[].source_type`) — `KNOWHOW` · `INSPECTION` · `ACTION`

---

## 5. 접근 제어

FR-22와 NFR-13이 **필수(M)** 이고, 수용 기준이 "화면과 **데이터 요청 모두**에서
담당 외 작업의 무단 조회·변경 차단"이다.

### 규칙

USER_SCENARIOS_v2 접근 범위 표가 정한 것이다.

| 구분 | 작업자 | 관리자 |
|---|---|---|
| 분석·조치·TASK | **담당 공정** | 전체 |
| 통계 | 담당 **공정**(RH 또는 LH) — v1.17 부터 상세와 같은 범위 | 전체 |
| 이전 근무자 상세 기록 | 같은 **공정** | 전체 |
| 근무자 관리 | 접근 불가 | 조회·편집 |

**작업자에게 담당 공정 밖은 예외 없이 막힌다.** 심각도 판정과 조치 기록도
마찬가지다. 예외가 없으므로 판정 계열 조회는 한 조건으로 끝난다.

```sql
-- 모든 판정 계열 조회가 타는 조건
WHERE :role = 'MANAGER' OR i.process_id = ANY(:my_process_ids)
```

`:my_process_ids`는 로그인 시 `app_user.process_ids`에서 읽어 세션에 실어둔
값이다. **조인도 서브쿼리도 없다.**

**통계 범위 = 공정 범위다 (v1.17).** v1.16 까지는 통계만 라인 범위를 따로 썼다.

### 구현 방침

**이 조건을 한 함수에 몰아넣고 모든 조회가 거치게 한다.** 엔드포인트마다 손으로
붙이면 반드시 한 군데를 빠뜨리고, 빠뜨린 곳은 조용히 열려 있는다.

---

## 6. 주요 질의

화면이 실제로 부르는 것만 적는다. API 계약의 뼈대가 된다.

### 미처리 작업 (S-10, 교대 승계)

```sql
SELECT t.*, i.sample_id, i.status
FROM task t
JOIN inspection i ON i.inspection_id = t.inspection_id
WHERE i.process_id = :process_id
  AND t.completed_at IS NULL
ORDER BY t.created_at;
```

`status = 'NEW'`를 추가하면 새 알림만, 빼면 **확인했지만 조치가 남은 것까지**
나온다. B-8.5가 요구하는 "새 알림이 아니더라도 남은 작업을 확인할 수 있어야
한다"가 이 질의다.

### 분석 결과 상세 (S-03)

```sql
SELECT i.*, s.image_paths, s.weld_type, s.steel_type, s.thickness_mm,
       d.defect_code, d.probability
FROM inspection i
JOIN weld_sample s ON s.sample_id = i.sample_id
LEFT JOIN inspection_defect d
       ON d.inspection_id = i.inspection_id AND d.is_over_threshold
WHERE i.inspection_id = :id
  AND (:role = 'MANAGER' OR i.process_id = ANY(:my_process_ids));
```

**채널 점수와 심각도는 `inspection` 안에 있어 조인이 필요 없다.** 소재·두께·이음도
`weld_sample` 한 번 조인으로 끝난다.

### 통계 (S-01)

```sql
SELECT i.status, COUNT(*)
FROM inspection i
JOIN process p ON p.process_id = i.process_id
WHERE i.inspected_at >= :from AND i.inspected_at < :to
  AND (:role = 'MANAGER' OR p.line_code IN (:my_lines))
GROUP BY i.status;
```

**v1.17 부터 통계도 공정 범위다** (라인 폐지 — `scope_statistics` 는 `scope_by_process` 와 같다).

### 유사 노하우 (FR-09, RAG)

```sql
SELECT knowhow_id, title, content
FROM knowhow
WHERE defect_codes && :codes
ORDER BY embedding <=> :query_vec
LIMIT 5;
```

1차로 결함 코드로 좁히고 2차로 벡터 거리로 정렬한다.

### 판정 이력 검색 (FR-14)

기간·결함 유형·판정 상태로 거르고 페이지 단위로 자른다. 결함 유형 필터는
`inspection_defect`를 `EXISTS`로 탄다.

---

## 7. 물리 설계 (PostgreSQL)

### 타입 대응

3장의 표는 읽기 쉽도록 표준 SQL 표기를 유지한다. 실제 DDL은 아래로 옮긴다.

| 문서 표기 | PostgreSQL | 비고 |
|---|---|---|
| `BIGINT` (PK) | `BIGINT GENERATED ALWAYS AS IDENTITY` | |
| `BIGINT` (FK·일반) | `BIGINT` | |
| `TIMESTAMP` | `TIMESTAMPTZ` | 교대·기간 조회가 있어 시간대를 갖는 쪽으로 둔다 |
| `JSON` | `JSONB` | 항목이 굳으면 컬럼으로 승격 |
| `TEXT[]` · `BIGINT[]` | 그대로 | GIN 인덱스 |
| `DECIMAL(p,s)` | `NUMERIC(p,s)` | |
| `vector(768)` | `vector(768)` | pgvector 확장 필요 |
| `VARCHAR(n)` · `TEXT` | 그대로 | |

### 제약

| 테이블 | 제약 |
|---|---|
| `process` | `CHECK (line_code IN ('A','B'))` — `line` 테이블을 없앤 자리를 대신한다 |
| `process` | `UNIQUE (line_code, process_no)` |
| `task` | `UNIQUE (inspection_id)` — 판정 1건당 TASK 1개 |
| `action_record` | `CHECK (result_status IN (…4값))` — FR-06 의 재검사 상태 |
| `inspection_defect` | `CHECK (defect_code IN ('C01'…'C11'))` — 코드표 밖의 값을 막는다 |
| `inspection` | `process_id NOT NULL` — 권한 구멍 방지 |
| `weld_sample` | `batch_id NOT NULL` — 분할 키라 비어 있으면 BR-02 검증이 안 된다 |
| `app_user` | `process_ids`의 원소가 실제 `process_id`인지 **애플리케이션에서 검증** — 배열이라 FK가 없다 |

### 인덱스

**데이터가 5만 5천 행 규모라 대부분 불필요하다.** 아래만 둔다.

| 테이블 | 컬럼 | 목적 |
|---|---|---|
| `inspection` | `process_id` | **모든 권한 검사가 탄다** |
| `inspection` | `inspected_at` | 기간 검색·추세 집계 |
| `task` | `completed_at` | 미처리 작업 조회 |
| `user_session` | `expires_at` | 만료 세션 정리 |
| `weld_sample` | `batch_id` | **BR-02 배치 교집합 검증** |
| `knowhow` | `defect_codes` (GIN) | RAG 1차 필터 |

FK 인덱스는 ORM이 만든다. `app_user.process_ids`는 5행짜리라 인덱스가 필요
없다. **벡터 인덱스(HNSW·IVFFlat)도 만들지 않는다** — 노하우가 수백 건이면
정확 탐색이 근사 탐색보다 빠르고 정확하다.

**측정 없이 인덱스를 늘리지 않는다.**

### 마이그레이션

**도구를 쓰지 않는다.** 시연 전까지 지켜야 할 운영 데이터가 없어 스키마를 다시
만들고 시드를 재적재하면 된다. 운영 데이터가 생기는 시점에 다시 판단한다.

---

## 8. 시드 데이터

없으면 로그인조차 안 되는 것들이다.

| 테이블 | 내용 | 출처 |
|---|---|---|
| `process` | A1·A2·A3 · B1·B2·B3 (6행) | 고정 |
| `app_user` | 작업자 4명 + 관리자 1명. `process_ids`에 담당 공정을 넣는다 | REQUIREMENTS_v2 A-7 시연 구성 |

담당 배정은 김길동 A1·A2 / 크리스티나 A3 / 박수진 B1 / 독고수진 B2·B3이다.

**비밀번호는 문서에 적지 않는다** (BR-04). 시드 스크립트가 해시를 만들고, 실제
값은 별도로 전달한다.

Intel 데이터 적재는 **`manifest.csv` 한 행이 `weld_sample` 한 행**이 되고, 모델
추론 결과로 `inspection` 계열을 채운다. **`inspection.process_id`는 배치를
6공정에 라운드로빈으로 배정한다** — Intel 데이터에 공정 개념이 없어 시연용
임의 매핑이다.

---

## 9. CRUD 매트릭스

**빠진 테이블이나 아무도 쓰지 않는 테이블을 찾기 위한 표다.**

| FR | 기능 | 주요 테이블 | CRUD |
|---|---|---|---|
| FR-01 | 샘플 입력·조회·표시 | `weld_sample` | C R |
| FR-02 | 멀티모달 이상 판별 | `inspection` | C |
| FR-03 | 결함 9종 다중 라벨 분류 | `inspection_defect` | C |
| FR-04 | 심각도 판단 근거 제시 | `inspection` · `inspection_defect` | R U |
| FR-05 | 스트림 시뮬레이션 순차 판정 | `inspection` | C R |
| FR-06 | 조치·전후 값·재검사 기록 | `action_record` | C R U |
| FR-07 | 노하우·환경 조건 입력·저장 | `knowhow` · `inspection`(`env_*`) | C R U |
| FR-08 | 보고서 생성 | `report` | C R U |
| FR-09 | 유사 사례·성공 조치 조회 | `knowhow` · `action_record` | R |
| FR-10 | 역할별 품질 통계 | `inspection` · `inspection_defect` · `process` | R |
| FR-11 | 두 종류 알림음 | `inspection` · `task` | R |
| FR-13 | 화면 필수 표시 항목 | 전체 | R |
| FR-14 | 판정 이력 검색·필터 | `inspection` · `inspection_defect` | R |
| FR-15 | 기록자 남기기 | `app_user` · `inspection` · `action_record` · `knowhow` · `process` | R |
| FR-16 | 이미지·센서·오디오 시각화 | `weld_sample` | R |
| FR-17 | 보고서 파일 내려받기 | `report` | R |
| FR-20 | 사번 로그인·로그아웃 | `app_user` · `user_session` | C R U |
| FR-21 | 계정 사전 등록 | `app_user` | C |
| FR-22 | 역할·담당 범위 접근 제어 | `app_user` · `process` · `inspection` | R |
| FR-23 | 분석 결과 메인·입력 유실 방지 | `inspection` · `task` | R |
| FR-24 | 공정 단위 TASK 관리 | `task` · `inspection` | C R U |
| FR-25 | 교대 인수인계 | `task` · `action_record` | R U |
| FR-26 | 근무자 관리 | `app_user` · `process` | R U |
| FR-27 | 관리자 호출 | `supervisor_call` | C R U |

**FR-19는 없다.** `REQUIREMENTS_v2.md`에서 공개 회원가입이 범위 밖으로 빠지면서
번호가 비었다.

FR-12(입력 소스 추상화)와 FR-18(실패 상황 안내)은 DB를 직접 다루지 않아 제외했다.

---

## 10. 미결정 사항

**스키마를 막는 것은 없다.**

| 항목 | 상태 |
|---|---|
| 세션 만료 시간 | 미정 — 방식은 `user_session`으로 확정. 구현 기본값 8시간, 환경 변수 `SESSION_TTL_HOURS`로 조정 |
| `inspection.env_conditions` 항목 | 화면 설계 확정 후. `JSONB`라 스키마는 안 막힌다 |
| TASK 완료를 되돌릴 수 있는지 | 미정. 컬럼이 nullable이라 양쪽 다 가능 |
| 보고서·공유 노하우·유사 사례의 작업자 세부 권한 | [확인 필요] — REQUIREMENTS_v2 B-9. **판정·조치 기록은 여기 해당하지 않는다**. 11-10 결정(코드 반영): 유사 사례의 과거 조치는 담당 공정 범위, 인수인계(`report.report_type = 'HANDOVER'`, 11-23 없앰)는 해당 공정 작업자도 생성·조회·확정(`report.process_id` 가 담당 공정). 보고서 5종·공유 노하우는 그대로 대기 |

### 요구 문서 쪽 숙제

스키마가 아니라 `REQUIREMENTS_v2.md`를 고쳐야 하는 것들이다.

| 항목 | 내용 |
|---|---|
| **완료 버튼의 화면 배치** | B-7의 S-06·S-10 어디에도 완료 버튼이 없다. B-9가 "최종 완료 기준과 **화면 배치**"를 `[확인 필요]`로 잡아둔 자리다 |
| 재검사에서 추가 조치가 필요한 경우 | 완료를 다시 열어줄 것인가. B-9의 나머지 절반 |
| **v2.3 B-6 서술** | "평가 단위 = 이미지 1장, 근거는 서비스 입력 단위가 1장이기 때문"인데 서비스 입력 단위는 샘플이다 (3.2) |

BR-13에 따라 확인되지 않은 값은 `[확인 필요]`로 비워 둔다. **임의로 채우지
않는다.**

---

## 11. 결정 이력

| 판 | 날짜 | 내용 |
|---|---|---|
| v0.1 | 09-10 | 최초 초안. 14테이블 |
| v0.2 | 09-18 | `REQUIREMENTS_v2.md` 반영 — 역할·공정·TASK·관리자 호출 추가. 20테이블 |
| v0.3 | 09-21 | 팀원의 `db-schema-role-extension-draft.md` 병합 |
| v1.0 | 09-21 | DBMS·심각도 등급·완료 기준·집계 규칙·임베딩 모델 확정. 전체 재작성 |
| v1.1 | 09-21 | 테이블 20 → 13 |
| v1.2 | 09-21 | `batch`까지 접어 12 |
| v1.3 | 09-21 | `work_assignment`까지 접어 11. 각 테이블이 무엇을 담는지 2-1에 추가 |
| v1.4 | 09-28 | 변형 제거 — 결함 코드 10 → 9종. Crater_Cracks를 `C10`→`C09`로 당김. `inspection_defect.defect_code` CHECK 추가 (09-23 팀 결정 반영) |
| v1.22 | 11-23 | **보고서의 교대 인수인계 제거 — 스키마 변경 없음.** 11-23 팀 회의 — 작업자 로그인 팝업(근무 시작 전 확인)과 헷갈려 불필요. `POST /api/reports/handover` 삭제, 예전 `HANDOVER` 행은 지우지 않고 API 가 목록·상세에서 감춘다(`report_type` CHECK 그대로). 보고서는 관리자만 |
| v1.21 | 11-17 | **`user_session.read_only` 추가 — 읽기 전용 접속 링크(발표용 QR).** `GET /api/auth/view/<키>` 가 비밀번호 없이 읽기 전용 세션을 만들고, 그 세션의 바꾸는 요청은 전부 403. 11-13 보조강사님 피드백. 기존 DB 는 README 따라잡기 SQL. (v1.20 은 `feature/translation-cache-cleanup` 의 `action_record_translation.last_used_at` 과 번호를 나눠 두었다) |
| v1.19 | 11-16 | **메모 영어 저장 — 저장할 때 영어로 번역, 볼 때 보는 사람 언어로 번역.** 스키마 변경 없음(`content_language='en'`). 영어로 못 바꾸면 저장하지 않는다. 번역 지시문에 용접 현장·글 종류·용어집. 11-16 팀 회의. 기존 DB 는 README 따라잡기 SQL(조치 번역 비우기 포함). (v1.18 은 `feature/drive-inbox` 의 `drive_inbox_file` 과 번호를 나눠 두었다) |
| v1.18 | 11-11 | **`drive_inbox_file` 추가 — Drive 수신함이 본 사진 한 장.** `file_id`(Drive 파일 ID, PK) · `name` · `side`(RH·LH, 올린 폴더) · `taken_at` · `status`(DONE·HOLD·ERROR) · `note`(보류·오류 사유) · `sample_id` · `inspection_id` · `created_at`. 처리 여부를 Drive 가 아니라 DB 가 기억한다(Drive 는 읽기 전용). 판정을 지워도 기록은 남게 `sample_id`·`inspection_id` 에 FK 를 걸지 않았다. 올린 부품의 `weld_sample` 은 `sample_id = field/up-<rh|lh>-<촬영 시각>`, `split = 'UPLOAD'`, `category` 없음. 새 테이블이라 `create_all()` 로 생긴다 |
| v1.17 | 11-10 | **공정 체계 RH / LH 전환 — `process` 6행 → 2행(`code` RH·LH, id 1·2 고정), `line_code`·`process_no` 삭제.** 판정의 공정은 부품 side(`app/services/part_side.csv`)로 서버가 정한다. 작업자 담당 1개, 통계 범위 = 공정 범위, API 의 `line_code` 삭제, `InspectionOut.side`·`stats.by_bead` 추가. 소민 11-06 결정(`API_REQUESTS.md` 14절 R1~R9). 기존 DB 는 `scripts/migrate_rhlh.py` |
| v1.16 | 11-06 | **`knowhow_photo` 추가 — 현장 지식에 직접 올린 사진(경로만, 글당 5장).** 소민 11-05 최종 요청 A3. 테이블 13 → 14. (v1.15 는 `feature/rag` PR #76 — `knowhow.embedding` 채움, 스키마 변경 없음 — 과 번호를 나눠 두었다) |
| v1.15 | 11-03 | **RAG 구현 — `knowhow.embedding` 채움.** 스키마 변경 없음. 유사 사례 검색(`<=>` 코사인, 6장 질의 그대로)·인수인계 구역 8개·보고서 근거를 임베딩 순으로. 인수인계 `report.params` 에 `scope·period_from·period_to·open_tasks·actions` |
| v1.14 | 11-02 | **메모 번역 흐름 개편 — 원어 그대로 저장, 다른 언어로 볼 때만 번역.** `action_record.content_language` 추가(새 기록 = 작성 언어, 이전 기록 = `'en'`). 저장 때 번역·미리 번역 제거(사용자 결정, 호출 12번 → 0번). `action_record_translation` 은 조회 때 채운다 |
| v1.13 | 10-30 | **판정 단위 사진 1장 → 세트(제품 1개 = 비드 사진 5장).** `inspection.beads JSONB` 추가, `image_no` 는 단일 사진 판정(스트림 Intel)에만. 10-28 사용자 결정(API_REQUESTS.md 11절), 프론트 세트 화면 반영 완료에 맞춤. 현장 샘플은 부품(`part_no`) 1개 = 사진 5장으로 적재(`load_field.py`) |
| v1.12 | 10-30 | 결함 코드 `C10` Missing_Weld(작업 누락) · `C11` Off_Weld(편용접) 추가 — 현장 분류 모델 클래스(10-30 팀 결정 "코드 2개 추가"). `inspection_defect` CHECK 11종. 판정 규칙(라벨별 임계값)은 유지(같은 날 "보류") |
| v1.11 | 10-29 | `knowhow.source_language` · `translations` 추가 — 현장 지식도 공지처럼 저장 때 언어별 번역(제목·본문·조건 글 4칸). 프론트 요청 API_REQUESTS.md 12절 |
| v1.10 | 10-28 | `app_user.allowed_languages` 추가(관리자가 정한 허용 언어), `notice` 테이블 추가(전체 공지·언어별 번역). 프론트 요청 API_REQUESTS.md 7~10절 |
| v1.7 | 10-13 | `supervisor_call.completed_by` · `completed_at` 추가 — 호출을 요청 → 확인 → 완료 세 단계로. 화면(최종 HTML)의 호출 패널과 맞춤. 프론트–백엔드 연결과 함께 |
| v1.6 | 09-29 | **판정 단위 샘플(5장 평균) → 사진 1장.** `inspection.image_no SMALLINT` 추가. 현장은 샘플당 카메라 1대 (김광수 결정). 정의서 B-6 과 일치 |
| **v1.5** | **09-28** | **`user_session.process_ids` 추가** — 3.11의 "로그인 시점 담당을 세션에 싣는다"를 컬럼으로. 인증 API 구현과 함께 |

### 접은 9개와 되돌리는 조건

| 없앤 테이블 | 흡수한 곳 | 되돌리려면 |
|---|---|---|
| `batch` | `weld_sample`의 파라미터 7컬럼 | 운영 중 파라미터를 수정하게 되면 |
| `sample_media` | `weld_sample`의 경로 3컬럼 | 미디어에 속성(촬영 시각·해상도)이 붙으면 |
| `channel_result` | `inspection`의 채널 6컬럼 | 4번째 채널이 생기면 |
| `severity_judgement` | `inspection`의 `severity_*` | 한 판정에 심각도가 여러 번 달리면 |
| `environment_condition` | `inspection`의 `env_*` | 항목이 굳어 컬럼으로 승격되면 재검토 |
| `knowhow_defect` | `knowhow.defect_codes` | 연결에 속성이 붙으면 |
| `report_citation` | `report.citations` | 인용을 보고서 밖에서 조회하게 되면 |
| `line` | `process.line_code` + `CHECK` | 라인에 속성이 붙으면 |
| `work_assignment` | `app_user.process_ids` | 배정 이력·기간이 필요해지면 |

**접는 방향은 되돌리기 쉽다.** 컬럼을 테이블로 분리하는 것은 언제든 되지만,
그 반대는 데이터 이관이 필요하다.

### 요구 문서에 답이 없어 팀이 고른 것

**이견이 있으면 이 목록만 보고 뒤집는다** (BR-05).

| 항목 | 선택 |
|---|---|
| DBMS | PostgreSQL + pgvector |
| 심각도 등급 | `USE_AS_IS` / `REPAIR` / `REJECT` |
| 담당 배정 편집 | 관리자가 편집 가능 |
| TASK 완료 조작 | 작업자의 완료 버튼 |
| 담당 변경 이력 | 남기지 않고 로그인 시점 담당으로 결정 |
| 역할 코드 | `role = MANAGER` / `WORKER` |
| 세션 | DB 테이블 `user_session` (JWT 아님) |
| 재검사 | 새 판정을 만들지 않음 |
| 교대 인계 | 별도 테이블 없음 |
| 마이그레이션 도구 | 쓰지 않음 |
| 판정 단위 | **세트 — 제품 1개 = 비드 사진 5장** (`inspection.beads`, v1.13). 비드마다 사진 1장을 따로 판정하고 세트로 모은다(평균이 아니라 "하나라도 결함"). 단일 사진 판정은 스트림 Intel 경로만(`image_no`) |
| 임베딩 | `intfloat/multilingual-e5-base` · 768 |
| **테이블 수** | **11 — 1:1과 고정 개수는 컬럼으로 접는다** |

---

## 12. 관련 문서

| 문서 | 내용 |
|---|---|
| `요구사항_정의서_명세서_v2.3_정본.docx` | 기준 문서 — A-7 ①·② · Part B · B-6 측정 정의 |
| `REQUIREMENTS_v2.md` (2026-09-18) | 기준 문서 — 계정·역할·TASK·호출·화면 |
| `USER_SCENARIOS_v2.md` (2026-09-18) | 화면별 사용자 흐름 US-01~US-17 |
| `db-schema-role-extension-draft.md` (노션 9/21 아카이빙 첨부) | 역할·라인·공정 접근제어 초안 — v0.3에서 병합, 3건은 2-1에서 변경 |
| [backend/README.md](../backend/README.md) | **이 설계를 실제로 띄우는 법** — 실행 · 시드 · 기존 DB 따라잡기 SQL · API |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 시스템 구조 · 개체 목록 |
| [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) | 목적 · 범위 · 업무 규칙(BR) |
| [CONVENTION.md](CONVENTION.md) | 개발 규칙 |
| [모델_실험_결과.md](MODEL_EXPERIMENTS.md) | 실험 3 — 뷰 결합 측정 (3.2의 근거) |
