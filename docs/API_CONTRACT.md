# API 계약 (초안)

*실증-03 · 로봇 용접 품질 이상 탐지·대응 AI 시스템*
*v0.1 · 2026-09-22 · 상태: **초안 — 스크럼 합의 전. 구현 착수 금지***

---

## 0. 이 문서의 위치

**BR-05가 "공통 인터페이스와 API 계약을 임의로 변경하지 않는다"이다.** 계약이
아직 없어 "변경"은 아니지만, 혼자 정해서 굳히면 다음 사람이 바꿀 때 BR-05에
걸린다. 그래서 **초안 → 스크럼 합의 → 구현** 순서로 간다.

| | |
|---|---|
| 역산한 곳 | `frontend/src/mocks/` (소민, 09-17) · `데이터베이스_설계서.md` 6장 「주요 질의」 |
| 스키마 기준 | `backend/app/db/models.py` (v1.3 · 테이블 11개) |
| 화면 기준 | `REQUIREMENTS_v2.md` B-7 · 프로토타입 v9 |
| 합의 전까지 | 프론트는 `src/mocks/` 유지. 백엔드는 **엔드포인트를 구현하지 않는다** |

**새로 발명한 것이 아니다.** 프론트가 이미 만든 목 데이터가 필요로 하는 필드와,
설계서가 이미 적어둔 질의를 맞붙인 것이다.

> 설계서 6장 머리말 — *"화면이 실제로 부르는 것만 적는다. API 계약의 뼈대가 된다."*

---

## 1. ⚠️ 먼저 합의해야 하는 불일치 7건

**이것이 이 문서의 핵심이다.** 프론트 목 데이터와 DB 스키마가 서로 다른
지점이고, 여기를 정하지 않으면 엔드포인트를 못 그린다.

### 1-1. 심각도 값 체계가 다르다 ◆

| | 값 |
|---|---|
| 프론트 목 (`ActionMemo.sev`) | `경미` · `보통` · `중대` |
| DB (`inspection.severity_grade`) | `USE_AS_IS` · `REPAIR` · `REJECT` |

**DB 쪽이 9/21 스크럼에서 확정한 값이다** (D1 — 현장 실무 3단계). 프론트 목은
그 전에 만든 프로토타입 v9를 옮긴 것이다.

**제안** — DB 값으로 통일하고 화면 표기만 한글로 둔다.
`USE_AS_IS` = 그대로 사용 / `REPAIR` = 고치기 / `REJECT` = 폐기.

### 1-2. 비드 폭·볼록도가 DB에 없다 ◆

프론트 목에 `bead`(비드 폭 mm)와 `convex`(볼록도 mm)가 있는데 **스키마에 대응
컬럼이 없다.** 설계서 어디에도 치수 측정값이 없다.

**세 갈래다. 팀이 골라야 한다.**

| | 뜻 | 대가 |
|---|---|---|
| A. 화면에서 뺀다 | 프로토타입의 장식이었다고 본다 | 프론트 화면 수정 |
| B. 모델이 낸다 | 검출 박스에서 계산해 컬럼 2개 추가 | **측정 근거가 없다.** fiducial 마커 없이 픽셀→mm 환산 불가 |
| C. 사람이 입력한다 | 조치 기록에 넣는다 | `action_record`에 필드 추가 |

**제안은 A다.** B는 스케일 기준이 없어 숫자를 지어내게 된다 (BR-13 위반).

### 1-3. 판정 신뢰도(`conf`)가 DB에 없다 ◆

프론트가 `conf: 49` 같은 "판정 신뢰도 %"를 쓰는데 DB에는 채널 점수 3개
(`image_score`·`audio_score`·`sensor_score`)만 있다.

**제안** — 저장하지 않고 **응답에서 계산해 내려준다.** 세 채널 점수에서
파생되는 값이라 컬럼으로 둘 이유가 없다. 산식은 합의 사항으로 남긴다.

> ⚠️ 목 데이터를 보면 `hold`일 때 `conf`가 49~61로 낮다. 즉 `conf`는
> **"채널이 서로 얼마나 일치하는가"** 에 가깝다. `is_conflict`와 같은 축이다.

### 1-4. 화면에 공정(process)이 없다 ◆◆ — 접근 제어와 직결

프론트 목은 `line: 'A라인'`만 갖고 있다. 그런데 **FR-22의 접근 제어 기준은
라인이 아니라 공정이다.**

설계서가 명시한 대로 **라인 범위와 공정 범위는 다르다.** 통계는 라인,
작업 상세는 공정이다. 화면에 공정이 안 보이면 작업자가 "왜 이건 안 보이지"를
이해할 수 없다.

**제안** — 목록·상세 응답에 `line_code`와 `process_no`를 모두 넣고, 화면에
`A-2` 형태로 표시한다.

### 1-5. 결함 확률의 표현이 다르다

| | 키 | 값 |
|---|---|---|
| 프론트 목 | `'스패터'` 한글 이름 | `86` (0~100 정수) |
| DB | `C02` 코드 | `0.8600` (0~1 실수) |

**제안** — API는 **코드 + 0~1 실수**로 내린다. 한글 표기는 프론트가 코드표로
매핑한다. 설계서 4장 코드 정의서가 이미 `C01~C10` ↔ 한글 대응표다.

이유 — 한글 이름을 키로 쓰면 표기가 바뀔 때마다 계약이 깨진다.

### 1-6. 사번 형식이 다르다

| | 예 |
|---|---|
| 프론트 목 (`SEED_ACCOUNTS`) | `20240137` (8자리) |
| DB 시드 (`app_user.login_id`) | `W0001` · `M0001` |

**제안** — 실제 현장 사번 체계를 모르므로 **DB는 형식을 강제하지 않는다**
(`VARCHAR(50)`, 이미 그렇다). 시연 계정을 어느 쪽으로 할지만 정하면 된다.

### 1-7. `read`(열람) 플래그가 B-8.5와 충돌한다

프론트 목에 `read: boolean`이 있다. 그런데 B-8.5는 **"새 알림은 열람만으로는
풀리지 않는다"** 이고 DB의 `task.status`도 `NEW` → `ACKNOWLEDGED` 전이가
**확인 스위치 조작(EXPLICIT) 또는 조치 기록 저장(ACTION_SAVED)** 둘뿐이다.

**제안** — `read`를 계약에서 뺀다. `task.status` 하나로 충분하다.

---

## 2. 공통 규약

### 2-1. 경로와 형식

- 접두사 `/api`
- 요청·응답 모두 `application/json; charset=utf-8`
- 시각은 **ISO 8601 UTC** (`2026-09-22T05:12:31Z`). 표시 시간대 변환은 프론트가 한다
- 날짜만 필요한 곳은 `YYYY-MM-DD`
- 필드명은 `snake_case` — DB 컬럼명과 같게 두어 매핑에서 실수를 줄인다

### 2-2. 인증

`user_session` 테이블에 난수 토큰을 저장한다 (설계서 3.11 · NFR-12).

**제안 — HttpOnly 쿠키.** 지금 프론트는 `sessionStorage`를 쓰는데, XSS가 나면
토큰이 그대로 읽힌다. 쿠키로 바꾸면 자바스크립트가 못 읽는다.

```
Set-Cookie: sid=<64자 난수>; HttpOnly; SameSite=Lax; Path=/; Max-Age=<초>
```

> **[확인 필요] 세션 만료 시간.** 설계서 9장 미결정 항목이다. 프론트 목은
> **8시간**을 가정하고 있다 (`SESSION_MS`). 교대 한 번을 덮는 값이라
> 합리적으로 보이나 팀 결정이 필요하다.

### 2-3. 접근 제어

**모든 판정 계열 조회가 `app/db/access.py`의 한 함수를 거친다.** 엔드포인트마다
손으로 조건을 붙이지 않는다 (`backend/README.md`).

| 대상 | 범위 |
|---|---|
| 판정 상세 · 이력 · TASK · 조치 | **공정** (`scope_inspections`) |
| 통계 | **라인** (`scope_statistics`) |

> **[확인 필요] 담당 밖 자원의 응답 코드.** `403`은 "그 ID가 존재한다"를
> 알려주고 `404`는 존재 자체를 숨긴다. FR-22의 수용 기준이 "무단 조회 차단"이라
> **`404`를 제안**하지만, 작업자가 "없는 건지 권한이 없는 건지" 모르면 혼란을
> 줄 수 있다.

### 2-4. 오류 형식

```json
{ "error": { "code": "FORBIDDEN_PROCESS", "message": "담당 공정이 아닙니다." } }
```

| 상태 | 언제 |
|---|---|
| `400` | 입력 형식 오류 |
| `401` | 세션 없음·만료·폐기 |
| `404` | 없거나 담당 밖 (2-3 참조) |
| `409` | 상태 전이 위반 (예: 이미 완료된 TASK를 다시 완료) |

### 2-5. 목록 페이지네이션

```
?page=1&size=50     →  { "items": [...], "page": 1, "size": 50, "total": 1234 }
```

---

## 3. 엔드포인트

### 3-1. 인증 — S-09

#### `POST /api/auth/login`

```json
{ "login_id": "W0001", "password": "..." }
```

```json
{
  "user_id": 1,
  "login_id": "W0001",
  "name": "김길동",
  "role": "WORKER",
  "processes": [
    { "process_id": 1, "line_code": "A", "process_no": 1, "name": "A-1" },
    { "process_id": 2, "line_code": "A", "process_no": 2, "name": "A-2" }
  ]
}
```

세션 쿠키를 함께 내린다. **담당 공정은 로그인 시점에 확정된다** — 근무 중
관리자가 담당을 바꿔도 이 세션에는 반영되지 않는다 (설계서 3.10).

실패는 `401`. **사번이 틀렸는지 비밀번호가 틀렸는지 구분해서 알리지 않는다.**

#### `POST /api/auth/logout`

`user_session.revoked_at`을 채우고 쿠키를 만료시킨다 (NFR-12). 응답 `204`.

#### `GET /api/auth/me`

로그인 응답과 같은 본문. 새로고침 후 세션 복원에 쓴다.

---

### 3-2. 통계 — S-01 대시보드 · **라인 범위**

#### `GET /api/stats/summary?from=&to=`

```json
{ "total": 142, "ok": 118, "ng": 19, "hold": 5, "defect_rate": 0.169 }
```

`ok`/`ng`/`hold`는 `inspection.status`의 `NORMAL`/`DEFECT`/`HOLD`다.

> **[확인 필요] 프론트 목이 ****`ok`****·****`ng`****·****`hold`**** 를 쓰고 DB는
> ****`NORMAL`****·****`DEFECT`****·****`HOLD`**** 를 쓴다.** 어느 쪽으로 통일할지
> 정해야 한다. **DB 값을 제안한다** — 설계서 4장이 "코드·DB·화면이 같은
> 문자열을 쓴다"로 정해둔 원칙이다.

#### `GET /api/stats/daily?from=&to=`

```json
[ { "date": "2026-09-22", "ok": 118, "ng": 19, "hold": 5 } ]
```

프론트 `DailyStat` 타입과 **그대로 맞는다.** 목 데이터가 60일치를 만드므로
기본 범위를 60일로 둔다.

---

### 3-3. 판정 — 공정 범위

#### `GET /api/inspections?from=&to=&status=&process_id=&page=&size=`

목록. 이력 화면과 S-03의 좌측 목록이 같이 쓴다.

```json
{
  "items": [
    {
      "inspection_id": 1056,
      "sample_id": "Burnthrough__12-04-22-0101-02__...",
      "line_code": "A",
      "process_no": 2,
      "status": "HOLD",
      "inspected_at": "2026-09-22T06:12:00Z",
      "is_conflict": true,
      "top_defects": [
        { "code": "C03", "probability": 0.8900 },
        { "code": "C02", "probability": 0.8600 }
      ],
      "task": { "task_id": 501, "status": "NEW", "completed_at": null }
    }
  ],
  "page": 1, "size": 50, "total": 1234
}
```

`top_defects`는 **임계값을 넘은 것만** 내린다 (`is_over_threshold`). 목록에서
10종을 다 내리면 응답이 무거워진다.

#### `GET /api/inspections/{id}`

S-03 상세. 설계서 6장의 질의가 그대로 대응한다.

```json
{
  "inspection_id": 1056,
  "sample_id": "...",
  "line_code": "A", "process_no": 2,
  "status": "HOLD",
  "threshold": 0.800,
  "is_conflict": true,
  "inspected_at": "2026-09-22T06:12:00Z",

  "channels": {
    "image":  { "score": 0.8200, "missing": false },
    "audio":  { "score": 0.1900, "missing": false },
    "sensor": { "score": 0.4500, "missing": false }
  },

  "defects": [
    { "code": "C01", "name": "기공", "probability": 0.8200, "over": true },
    { "code": "C02", "name": "스패터", "probability": 0.1700, "over": false }
  ],

  "sample": {
    "image_paths": ["...", "..."],
    "weld_type": "FILLET",
    "steel_type": "Fe410",
    "thickness_mm": 3.0
  },

  "severity": { "grade": null, "by": null, "at": null, "note": null },
  "actions": [
    {
      "action_id": 77,
      "content": "가스 유량 18 → 20L/min 올리고 재용접.",
      "param_before": { "gas_bar": 1.8 },
      "param_after":  { "gas_bar": 2.0 },
      "result_status": "PASS",
      "performed_by": { "user_id": 3, "name": "박수진" },
      "performed_at": "2026-09-22T06:33:00Z"
    }
  ],
  "task": { "task_id": 501, "status": "NEW", "acknowledged_at": null, "completed_at": null }
}
```

**`defects`****는 10종을 전부 내린다.** 임계값 미만도 화면이 막대로 보여준다.
`name`을 같이 내리는 것은 프론트가 코드표를 따로 들고 있지 않아도 되게 하려는
것인데, **표기 변경이 계약 변경이 되므로 뺄지 논의가 필요하다.**

**채널을 합치지 않는다.** 세 점수를 각각 보존해 S-04 병렬 표시에 쓴다
(설계서 설계 원칙).

#### `PATCH /api/inspections/{id}/severity`

```json
{ "grade": "REPAIR", "note": "그라인딩 후 재용접" }
```

**사람만 채운다** (FR-04 · AIR-06). 시스템은 이 값을 자동으로 넣지 않는다.
`severity_by`·`severity_at`은 서버가 세션에서 채운다.

---

### 3-4. 조치

#### `POST /api/inspections/{id}/actions`

```json
{
  "content": "토치 각도 재조정",
  "param_before": { "current_a": 180 },
  "param_after":  { "current_a": 170 },
  "result_status": "PASS"
}
```

**저장에 성공하면 그 판정의 TASK가 자동으로 ****`ACKNOWLEDGED`****가 된다**
(`ack_source = ACTION_SAVED`). 별도 호출이 필요 없다 — B-8.5의 두 경로 중 하나다.

**재검사는 새 판정을 만들지 않는다.** `result_status`로만 남긴다 (설계서 3.4).

---

### 3-5. TASK — 공정 범위

#### `GET /api/tasks?pending=true&process_id=`

`pending=true`면 `completed_at IS NULL`. **확인했지만 조치가 남은 것까지**
나온다 — 이것이 S-10 교대 승계 목록이다.

#### `POST /api/tasks/{id}/ack`

`NEW` → `ACKNOWLEDGED` (`ack_source = EXPLICIT`). **역방향 전이는 없다.**
이미 `ACKNOWLEDGED`면 `409`.

#### `POST /api/tasks/{id}/complete`

`completed_by`·`completed_at`을 채운다. **확인과 완료는 다른 축이다** —
`ACKNOWLEDGED`가 아니어도 완료할 수 있는지는 아래 미결정 항목이다.

> **[확인 필요] 이 엔드포인트를 어느 화면이 부르는가.** B-7의 S-06·S-10
> 어디에도 완료 버튼이 없다. B-9가 "최종 완료 기준과 화면 배치"를 [확인 필요]로
> 잡아둔 자리다. **화면 배치가 정해져야 이 엔드포인트의 형태가 확정된다.**

> **[확인 필요] 완료를 되돌릴 수 있는가.** 설계서 9장 미결정. 컬럼이
> nullable이라 양쪽 다 가능하다. 재검사에서 추가 조치가 필요해지는 경우가 있다.

---

## 4. 이번 판에서 다루지 않는 것

범위를 좁혀 둔다. 화면이 아직 없거나 결정이 안 끝난 것들이다.

| | 왜 |
|---|---|
| 노하우 (`knowhow`) · RAG 검색 | 프론트 메뉴가 아직 진입 불가 (`frontend/README.md`) |
| 보고서 (`report`) | 같음 |
| 관리자 호출 (`supervisor_call`) | 화면 미정 |
| 근무자 관리 (FR-26) | 관리자 전용 화면 미설계 |
| 판정 생성 (모델 → DB) | 모델이 아직 안 붙었다. 지금은 `make_demo_inspections.py`가 대신한다 |

---

## 5. 결정이 필요한 것 — 스크럼 안건

| # | 항목 | 제안 | 막는 것 |
|---|---|---|---|
| 1 | 심각도 값 체계 | DB 값(`USE_AS_IS`/`REPAIR`/`REJECT`) | 상세 화면 |
| 2 | **비드 폭·볼록도** | **화면에서 뺀다** | 상세 화면 · 스키마 |
| 3 | 판정 신뢰도 산식 | 응답에서 계산, 저장 안 함 | 목록·상세 |
| 4 | **화면에 공정 표시** | `line_code` + `process_no` 둘 다 | **접근 제어 전체** |
| 5 | 결함 표현 | 코드 + 0~1 실수 | 상세 화면 |
| 6 | 상태 값 | DB 값(`NORMAL`/`DEFECT`/`HOLD`) | 전체 |
| 7 | `read` 플래그 | 뺀다 (B-8.5 충돌) | TASK |
| 8 | 세션 만료 시간 | 8시간 (프론트 가정값) | 인증 |
| 9 | 담당 밖 응답 코드 | `404` | 접근 제어 |
| 10 | 인증 전달 방식 | HttpOnly 쿠키 | 인증 |
| 11 | **완료 버튼 화면 배치** | — (요구 문서 숙제) | TASK 완료 |
| 12 | 완료 되돌리기 | — | TASK 완료 |
| 13 | 결함 한글명을 응답에 넣을지 | 논의 | 상세 화면 |

**1·4·6이 먼저다.** 나머지는 이 셋이 정해지면 따라온다.

---

## 6. 합의 후 구현 순서

```
1. 서버 뼈대            → 검증: /api/health 200
2. 인증 3개             → 검증: 로그인 → 쿠키 → /auth/me 가 담당 공정을 돌려준다
3. 접근 제어 의존성     → 검증: 담당 밖 inspection 조회가 404
4. 통계 2개             → 검증: 목 DailyStat 과 같은 모양
5. 판정 목록·상세       → 검증: 프론트가 mocks 를 API 로 바꿔도 화면이 그대로
6. TASK · 조치          → 검증: 조치 저장 시 TASK 가 ACKNOWLEDGED 로 바뀐다
```

각 단계마다 **프론트가 목 데이터를 실제 응답으로 바꿔보고 화면이 안 깨지는지**
확인한다. 그것이 계약이 맞는지 보는 유일한 방법이다.

---

## 7. 개정 이력

| 판 | 날짜 | 내용 |
|---|---|---|
| v0.1 | 2026-09-22 | 최초 초안. 프론트 목 데이터와 설계서 6장에서 역산. **불일치 7건 · 결정 안건 13건 제기** |
