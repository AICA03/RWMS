# 프론트 → 백엔드 API 요청 (2026-10-20, 김소민)

최종 v4-3 HTML 화면을 React로 옮기면서 **백엔드에 아직 없는 기능**을 모았다. 프론트는 아래 계약을 기준으로 이미 구현해 두었고, 서버가 404/405를 주면 "서버에 아직 없는 기능" 안내만 띄운다. 계약이 달라지면 알려 주면 프론트를 맞춘다. 기존 API는 바꾸지 않는다.

모의 구현은 `frontend/preview/mock-api.cjs`에 있다(응답 모양 참고용).

> **진행 상황 (2026-10-21)**: 1~4절은 백엔드 커밋 1e3844a(`feature/prototype-api`, PR #15)로 integration 에 들어왔고, 실제 서버로 프론트 화면 동작을 확인했다. 집계 기준은 원본 HTML 과 같은 **모델 판정(status)** 으로 확정(5절의 "원본은 최종 판정 기준" 추정은 틀렸음). 6절 STT 는 아직 서버에 없다.

## 1. 현장 지식 수정·삭제 (FR-07)

| 요청                               | 설명                                                                                                           |
| ---------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `PATCH /api/knowhow/{knowhow_id}`  | 본인 글 또는 관리자만. body는 `KnowhowCreate`와 같음(title·content·conditions·defect_codes). 응답 `KnowhowOut` |
| `DELETE /api/knowhow/{knowhow_id}` | 본인 글 또는 관리자만. 204                                                                                     |

- `KnowhowOut`에 `author_name: str`(작성자 이름)을 넣어 주면 좋겠다. 지금은 `/api/users`가 관리자 전용이라 작업자 화면에서는 다른 작성자가 `#id`로 보인다. 같은 이유로 `ActionOut.performed_by`, `CallOut.requested_by`도 이름이 없다 → 대안: 모든 사용자가 읽을 수 있는 `GET /api/users/names` → `[{user_id, login_id, name}]`.
- 현장 지식 등록 작성자 (2026-11-10 구현): `KnowhowCreate`/수정에 선택한 `author_id?: int`(양의 정수)를 보낸다. 새로 지정할 작성자는 로그인한 본인 또는 관리자만 허용하며 서버도 검사한다(다른 작업자 403, 없는 계정·잘못된 ID 422). 생략·`null`이면 등록은 본인, 수정은 기존 작성자를 유지한다. 관리자가 작업자 글을 수정할 때 기존 작성자 유지도 허용한다. 이름·역할은 `GET /api/users/names`에서 읽는다.
- 글·사진 수정과 삭제 권한은 기존대로 작성자 본인 또는 관리자다. 작업자가 사진과 함께 관리자를 작성자로 선택하면 본문·사진 저장을 먼저 끝내고 마지막에 작성자를 변경한다. 중간 실패 후 재시도는 이미 생성된 글·사진 ID를 유지한다. 작성자를 관리자로 바꾼 후에는 작업자가 그 글을 수정할 수 없다.
- `conditions` 키는 프론트가 정했다: `source`(연결 작업 `W-…`), `material`, `thickness`, `current`, `voltage`, `gas`, `other`, `situation`, `judgment`, `result`(done/unchecked/needed/waiting), `caution`. 백엔드에서 검증하거나 컬럼으로 올려도 된다.

## 2. 보고서 종류 확장 (FR-08)

원본 화면에는 5종이 있다. 지금 서버는 5종을 다 만든다. (`handover` 인수인계는 11-23 팀 회의로 없앴다 — 작업자 로그인 팝업 `HandoffSummary.tsx` 와 헷갈렸다)

| 요청                               | 설명                                                                                                            |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `POST /api/reports/performance`    | 품질 목표 대비 실적. body `{period_from, period_to, process_id?, params: {target_rate: number}}`                |
| `POST /api/reports/change`         | 변동점 관리. body `{process_id?, params: {change_at: datetime, change_note: str}}` — 변경 시점 앞뒤 10건씩 비교 |
| `POST /api/reports/nonconformance` | 불량·부적합. body `{inspection_ids: number[]}` (1건 이상)                                                       |
| `POST /api/reports/notice`         | 부적합 통보서. body `{inspection_ids: number[]}`                                                                |
| `POST /api/reports/quality` (확장) | 기존 body에 `process_id?`, `inspection_ids?`(대표 불량 사례, 최대 5건) 추가                                     |
| `PATCH /api/reports/{report_id}`   | 확정 전 초안 저장. body `{draft_content: str}`. 응답 `ReportOut`                                                |

- `ReportOut.report_type`에 `PERFORMANCE`·`CHANGE`·`NONCONFORMANCE`·`NOTICE` 추가. `citations`에는 `inspection_id`를 넣어 주면 프론트가 작업 상세 링크를 건다.
- 선택: 초안을 구역별로 주려면 `sections: [{title, text}]`를 추가. 지금 프론트는 `draft_content` 전문을 한 칸에서 수정한다.
- 작성·검토·승인란은 `final_content` 머리에 글로 넣는다(별도 필드 요청 없음).

## 3. 근무 예정 (근무자 관리 캘린더)

지금은 브라우저 탭(sessionStorage)에만 저장된다. 서버 저장이 필요하다.

| 요청                                | 설명                                                                                                    |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `GET /api/shifts?date_from&date_to` | 기간 안 근무 예정. 관리자는 전체, 작업자는 본인                                                         |
| `POST /api/shifts`                  | 관리자만. body `{user_id, date, start: "09:00", end: "18:00", overnight: bool, task: str}` → `ShiftOut` |
| `DELETE /api/shifts/{shift_id}`     | 관리자만. 204                                                                                           |

`ShiftOut = {shift_id, user_id, date, start, end, overnight, task, created_at}`. 같은 사람의 시간 겹침은 서버에서 409로 막아 주면 프론트 검사와 이중이 된다.

- 이것이 생기면 TASK 알림의 "작업 당시 담당자" 줄(원본 `taskOrigin`)도 붙일 수 있다.

## 4. 통계 필터 (관리자 통계)

`GET /api/stats`에 `line_code`, `process_id`, `user_id`(작업자 담당 범위) 쿼리와 `by_process: [{process_id, normal, defect, hold}]`를 추가해 주면, 지금 화면에서 `/api/inspections` 최대 1,000건으로 세는 라인·공정별 집계를 서버 집계로 바꿀 수 있다. 우선순위는 낮다.

- **(2026-10-26 추가)** 팀 결정으로 화면 집계 기준이 **확정 판정**(작업자 최종 판정이 있으면 그것, 없으면 모델 판정)으로 바뀌었다. `GET /api/stats` 에 `basis=final` 옵션(기본 `model`)을 두어 같은 기준으로 집계해 주면 화면·서버 숫자가 맞는다. 최종 판정은 조치(`action_record.content` 의 `[판정:…]`, `result_status`)에서 읽는다.

## 6. 음성 → 글 (STT, 조치 메모 받아쓰기)

2026-10-21 신성우 님이 공유한 `stt_mvp_share`(OpenAI `gpt-4o-mini-transcribe`, httpx 직접 호출)를 기준으로 맞췄다. 프론트는 `POST /api/stt/transcribe` 에 multipart `audio`(webm, 파일명 memo.webm)를 보내고 `{text, model}`을 받아 조치 메모에 받아쓴다.

팀 backend 에 넣을 때 부탁할 것:

| 항목        | 공유본                              | 팀 코드에 맞춰 바꿀 곳                                                                                               |
| ----------- | ----------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| 경로        | `POST /stt/transcribe`              | **`/api/stt/transcribe`** — 다른 라우터처럼 `/api` 접두사. Vite 개발 프록시와 운영 웹서버가 `/api`만 백엔드로 넘긴다 |
| 로그인 확인 | `app.auth.get_current_principal`    | 팀의 `app.api.deps.current_user`                                                                                     |
| 응답 스키마 | `app/schemas.py` 의 `TranscriptOut` | 팀은 `app/schemas/` 패키지 → `schemas/stt.py` 로                                                                     |
| 의존성      | `httpx>=0.28`                       | 팀 `requirements.txt` 에는 `httpx>=0.27` 이미 있음                                                                   |
| 키          | `OPENAI_API_KEY` 환경변수           | `.env` 에만, 커밋 금지(BR-04)                                                                                        |

- 응답 코드와 화면 동작: 503(키 없음)·404(라우터 없음) → 브라우저 내장 음성 인식으로 대체 안내, 413 → "짧게 나눠 말해 주세요", 415 → 녹음 형식 안내, 502 → 변환 실패 안내. 결과는 저장하지 않고 메모 칸에만 넣는다(공유본 설계와 같음).
- 용어 힌트(`DOMAIN_TERMS`)에 결함 9종이 이미 들어 있다. `융합불량`은 화면 표기 `융합 불량`과 띄어쓰기가 다르니 둘 다 넣어 주면 좋겠다.
- 확인한 것(2026-10-21, 로컬 시험 서버에 공유본 `app/stt.py` 를 그대로 실어서): 화면 → 서버 요청 모양 일치, 401·400·415·503 응답이 화면 안내로 이어짐. **키가 없어 실제 전사는 미확인** — 키를 받으면 같은 방법으로 바로 확인 가능.

## 7. 계정 설정 — 언어 (상단 바 설정 패널, 2026-10-22)

설정 패널(톱니바퀴)에서 고른 **화면 언어**를 계정에 남기고 싶다. 지금은 브라우저(localStorage)에만 저장하고, 아래 요청을 보내 본 뒤 404/405 면 안내만 띄운다. 번역(문구 전환)은 프론트가 나중에 한다.

| 요청                  | 설명                                                                                                                                                                        |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `PATCH /api/users/me` | 로그인한 본인. body `{language: "ko" \| "en" \| "id" \| "th" \| "km" \| "si"}` (한국어·영어·인도네시아어·태국어·크메르어·싱할라어, 10-22 확정). 응답 `UserOut`(+`language`) |
| `GET /api/auth/me`    | 응답 `UserOut` 에 `language` 포함 (기본 `ko`) — 다른 기기에서 로그인해도 같은 언어로                                                                                        |

- 테마·알림 소리·요약 팝업·판정 기준은 기기별 취향이라 브라우저에만 둔다(요청 없음).
- 모의 구현: `preview/mock-api.cjs` 의 `PATCH /api/users/me`.

## 8. 전체 공지 (관리자 → 작업자, 2026-10-22)

관리자가 운영 관리 화면에서 전체 공지를 올리면 작업자에게 두 경로로 보인다 — ① 로그인할 때 뜨는 **이전 근무 요약 팝업 맨 위**, ② 이미 로그인해 있는 작업자에게는 화면 위 **새 공지 띠**(프론트가 `GET /api/notices/current` 를 30초마다 읽어 새 `notice_id` 가 보이면 띄움). 올릴 때 **게시 종료 일시**(`ends_at`, 비우면 무기한)를 정하고, 기간이 지나거나 관리자가 내리면(`closed_at`) 게시가 끝난다. 지난 공지는 목록에 남는다. **게시 중인 공지는 하나**만 — 새로 올리면 게시 중이던 것은 그 시각으로 내려간다.

| 요청                            | 설명                                                                                                |
| ------------------------------- | --------------------------------------------------------------------------------------------------- |
| `GET /api/notices/current`      | 게시 중인 공지. 로그인한 누구나. 없으면 **204**                                                     |
| `GET /api/notices`              | 전체 목록(지난 공지 포함), 최신순. 로그인한 누구나                                                  |
| `POST /api/notices`             | 관리자만. body `{content: string(1~500자), ends_at: datetime \| null}`. `ends_at` 은 지금 이후. 201 |
| `PATCH /api/notices/{id}/close` | 관리자만. 게시 중인 공지를 지금 내린다. 이미 내려간 공지면 409                                      |

응답 `NoticeOut`: `{notice_id, content, created_by, created_by_name, created_at, ends_at, closed_at}`. 게시 중 = `closed_at` 없음 **그리고** (`ends_at` 없음 또는 `ends_at` > 지금).

- **번역 (2026-10-26, 팀 결정: 서버가 외부 번역 API 로 번역)**: `POST /api/notices` 응답과 `GET /api/notices/current`·`GET /api/notices` 의 `NoticeOut` 에 `translations: {en, id, th, km, si}` 를 포함한다. 서버가 저장 시점에 외부 번역 API 로 생성하고, 실패한 언어는 빈 문자열(또는 키 생략)로 둔다 — 화면은 번역이 있으면 번역문을 크게, 한국어 원문을 작게 함께 보이고 없으면 원문만 보인다. `GET /api/notices/current?lang=xx` 로 한 언어만 받는 것은 선택(없어도 됨). 번역 API 키·비용은 백엔드가 관리한다.
- 읽음 처리는 서버에 두지 않는다 — 새 공지 띠의 「확인」은 브라우저(localStorage)에만 기억한다. 서버 읽음 기록이 필요해지면 그때 요청.
- 모의 구현: `preview/mock-api.cjs` 의 `/api/notices` (메모리).

## 9. 비밀번호 변경 (관리자 설정 › 계정, 2026-10-26)

설정 화면 계정 탭의 「비밀번호 변경」. 지금 서버에는 로그인·로그아웃만 있어서 본인이 비밀번호를 바꿀 길이 없다. 아래 요청을 보내 본 뒤 404/405 면 안내만 띄운다.

| 요청                          | 설명                                                                                                                                                      |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /api/users/me/password` | 로그인한 본인. body `{current_password, new_password}` (새 비밀번호 4~128자, `UserCreate.password` 와 같게). 성공 **204**, 현재 비밀번호가 틀리면 **400** |

- 바꾼 뒤 다른 기기 세션을 끊을지는 백엔드 판단.
- 모의 구현: `preview/mock-api.cjs` 의 `POST /api/users/me/password` (메모리).

## 10. 작업자 언어 설정 (관리자 › 근무자 관리 › 화면 언어, 2026-10-26) — **10-28 복구**

> **상태: 10-28 복구 — 다시 요청.** 10-27에 철회했다가 사용자(소민) 결정으로 되살렸다. 화면은 관리자 **근무자 관리**의 작업자 상세 패널(수진 bf5f9a7)에서 허용·기본 언어를 정하고, 작업자 설정 팝업은 허용 언어만 보여 준다. 관리자 설정은 팝업 그대로. 지금은 `src/pages/workerLanguages.ts`가 이 브라우저(localStorage `fp-worker-languages`)에만 저장한다. 백엔드 `feature/memo-i18n`의 `allowed_languages` 구현과 맞다.

관리자가 작업자마다 **허용 언어**와 **기본 언어**를 정한다. 지금은 `src/pages/workerLanguages.ts` 가 이 브라우저(localStorage `fp-worker-languages`)에만 저장하므로 다른 PC 에서는 초기값으로 돌아간다. 7절의 본인 언어(`PATCH /api/users/me`)와 합쳐서 계정에 남기고 싶다.

| 요청                         | 설명                                                                                                                                                                 |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/users`             | 응답 `UserOut` 에 `allowed_languages: string[]`, `language: string` 추가 (기본 `["ko"]`, `"ko"`). 근무자 관리·설정 표가 같은 목록을 쓴다                             |
| `PATCH /api/users/{user_id}` | 관리자만. body `{allowed_languages?: string[], language?: string}`. `language` 는 `allowed_languages` 에 들어 있어야 하며 아니면 422. 언어 코드는 7절과 같은 6종(`ko | en  | id  | th  | km  | si`) |
| `GET /api/auth/me`           | 응답에 `allowed_languages` 도 포함 — 작업자 설정 팝업은 이 목록만 보여 준다                                                                                          |

- 본인이 `PATCH /api/users/me {language}` 로 바꿀 때도 `allowed_languages` 밖이면 422.
- 모의 구현: `preview/mock-api.cjs` 에 아직 없음(브라우저 저장만). 서버 확정 후 `workerLanguages.ts` 를 API 호출로 바꾼다.

## 11. 비드 5개 세트 판정 (분석 결과, 2026-10-28)

제품 1건은 **비드 5개가 한 세트**다(10-28 사용자 결정, 기존 "공정당 사진 1장"을 대체). 분석 결과 화면은 맨 위에 세트 전체 판정, 아래에 비드 5장 썸네일과 선택한 비드의 판정을 보여 준다. 사진은 4:3(4000×3000) 고정.

| 요청                                                | 설명                                                                                                                                                                                                                                                                                                                                                                          |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/inspections`, `GET /api/inspections/{id}` | `InspectionOut` 에 `beads: BeadOut[]` 추가. `BeadOut = {bead_no: 1~5, image_url: string \| null, status: NORMAL \| DEFECT \| HOLD, image_score: number \| null, defects: DefectProbabilityOut[]}`. 기존 `status`·`defects`·`image_score` 는 **세트 판정**으로 유지(하나라도 DEFECT 면 DEFECT, 아니면 하나라도 HOLD 면 HOLD, 아니면 NORMAL). `image_urls` 는 비드 순서대로 5장 |
| `POST /api/inspections` (시연 도착)                 | 세트 1건 생성 시 비드 5개를 함께 만든다. 입력 모양은 백엔드 판단                                                                                                                                                                                                                                                                                                              |

- **상태(10-30 광수 답변)**: 미착수이고 시연 전에는 하지 않는다. 판정 단위가 사진 1장이라 시연은 1장 화면으로 간다.
- **오버랩(C04) 판정 제외(10-30 밤 팀 결정)**: 라벨이 오버랩이라도 정상. 서버는 확률을 그대로 주되 `is_over_threshold` 를 항상 false 로 둔다(`judgement.py NOT_JUDGED`). 프론트는 5종 밖 결함을 `is_over_threshold` 기준으로만 덧붙인다.
- **상태(10-30 저녁, 번복)**: **완료**(PR #55, integration `8b98710`). `POST /api/inspections {sample_id, process_id}` 가 항상 세트로 판정하고 `beads[]` 를 준다. `image_no` 는 받되 무시. 현장 샘플 ID 는 `field/<part_no>`(부품 1개 = 사진 5장). 프론트는 `image_no` 를 더 이상 보내지 않는다.
- `beads` 가 없으면(구 API) 화면은 세트 판정 1건을 비드 1개로 보여 준다 — 썸네일 줄·세트 배너가 안 뜨고 지금과 같다.
- 작업자 최종 판정(조치 메모)은 **세트 단위 1회** 그대로. 비드별 최종 판정은 두지 않는다 [확인 필요].
- 판정 이력·통계는 **세트 단위**로 센다 (10-28 사용자 확정).
- 모의 구현: `preview/mock-api.cjs` 의 `makeBeads()` — 세트가 DEFECT 면 1~2개 비드가 결함, HOLD 면 1개가 보류. 이미지는 `/api/mock-images/{id}-{bead_no}.svg`.

## 12. 현장 지식 번역 (현장 지식 목록·상세, 2026-10-29, 수진 작성 화면)

전체 공지(8절)와 같은 방식으로, 현장 지식 글도 **보는 사람의 화면 언어**로 번역문을 크게, 원문을 작게 함께 보여 준다. 화면은 이미 구현돼 있고(`src/pages/KnowhowPage.tsx`), 서버 응답에 아래 두 필드가 없으면 원문만 보인다.

| 요청                                                                                   | 설명                                                                                                                                                                                                                                                                                           |
| -------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/knowhow` · `POST /api/knowhow` · `PATCH /api/knowhow/{id}` 응답 `KnowhowOut` | `source_lang: "ko"\|"en"\|"id"\|"th"\|"km"\|"si"`(작성 언어, 없으면 `ko` 로 본다)와 `translations: {<lang>: {title?, content?, situation?, judgment?, caution?, other?}}` 추가. 작성 언어를 뺀 나머지 5개 언어. `situation·judgment·caution·other` 는 `conditions` 안의 같은 키 글을 번역한 것 |

- 서버가 저장(등록·수정) 시점에 외부 번역 API 로 생성한다. 실패한 언어·칸은 비워 두면 화면이 원문을 보여 준다. 키·비용은 백엔드 관리(공지와 같음).
- `source_lang` 은 서버가 정한다: 선택한 작성자 계정 언어(7절)가 있으면 그 값, 없으면 `ko`. 프론트는 등록 때 따로 보내지 않는다. 작성자를 변경할 때도 최종 작성자 계정 언어를 사용한다.
- 번역 대상에서 뺄 것: `conditions` 의 `source`(작업 ID)·`material`·`thickness`·`current`·`voltage`·`gas`·`result`(코드값)·`photos`(사진 data URL).
- 모의 구현: `preview/mock-api.cjs` 의 `fakeKnowhowTr()` — 번역 대신 `[언어코드] 원문` 을 돌려주는 표시 확인용.

## 13. 최종 버전 기준 재점검 (2026-11-05, 소민) — 노션 「11/5」 아카이빙 토글과 같은 내용

시연 범위가 아니라 **최종 제품** 기준. 프론트 호출 API 전체 ↔ integration(`82056c6`) 백엔드 라우트 ↔ REQUIREMENTS_v2 FR 목록을 대조했다. OpenAI 키는 있는 것으로 본다. **RH/LH 공정별 비드 불량률 통계는 제외**(11-06 노션 데이터 정의 뒤 별도 요청).

### A. 꼭 필요한 것

| #   | 항목                                                             | 지금 상태                                                                                                                                                                                                     | 요청                                                                                                                                                                                                               |
| --- | ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| A1  | 유사 사례 Top 3 · 보고서 근거 (RAG, FR-09·08 — 인수인계 초안은 11-23 제거) | 상세 보기 유사 사례는 **고정 데이터**(`ResultDetail.tsx` PAST). 백엔드 PR #76(feature/rag, OPEN)에 `GET /api/inspections/{id}/similar`·`POST /api/reports/handover` 확장·근거 임베딩 구현, integration 미머지 | ① PR #76 머지 ② `.env` `LLM_PROVIDER`·`LLM_MODEL`·키 ③ `python scripts/embed_knowhow.py` 1회 ④ 키 있는 PC에서 실제 LLM 호출 1건 확인. 프론트는 머지 뒤 `/similar` 응답으로 교체                                    |
| A2  | 판정 이력 서버 검색·페이징 (FR-14)                               | 프론트가 `/api/inspections` 전부 받아 브라우저에서 거르고 10건씩. 서버는 `status`·`defect_code`·`process_id`·`since_id`·`limit/offset`만                                                                      | `GET /api/inspections`에 `date_from`·`date_to`·`line_code`·`final_judge`(NORMAL/DEFECT/HOLD/NONE)·`action_status`(판정 대기/자동 완료/조치 완료)·`code`(작업 ID 부분 일치) 추가. `X-Total-Count` 유지, 최신순 고정 |
| A3  | 현장 지식 사진 업로드 (FR-07)                                    | `conditions.photos`에 data URL 문자열로 JSON 저장(최대 5장) — 목록마다 사진까지 내려와 느리고 DB 커짐                                                                                                         | `POST /api/knowhow/{id}/photos`(multipart, jpg/png, 5MB·5장) → `{photo_id, url}`; `DELETE /api/knowhow/{id}/photos/{photo_id}`; `KnowhowOut.photos: [{photo_id, url}]`. 저장 위치는 백엔드 판단                    |
| A4  | 정적 파일 캐시 헤더                                              | `main.py`가 `frontend/dist`를 `FileResponse`로 그대로 — Cache-Control 없음. 배포 뒤 옛 번들이 남아 Ctrl+F5 필요(11-05 재현)                                                                                   | `index.html` → `Cache-Control: no-cache`, `/assets/*` → `public, max-age=31536000, immutable`                                                                                                                      |
| A5  | 음성 → 글 (STT)                                                  | `POST /api/stt/transcribe` 구현·연결 완료. 키 없으면 503 → "직접 입력" 안내                                                                                                                                   | 운영 `.env`에 `OPENAI_API_KEY`, 실제 전사 1회 확인. 용어 힌트 `융합 불량` 포함 확인                                                                                                                                |

### B. 있으면 좋은 것

| #   | 항목                                    | 지금 상태                                      | 요청                                                                                                          |
| --- | --------------------------------------- | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| B1  | 오늘의 브리핑 문장 (작업자·관리자 통계) | 프론트 템플릿, 원인 칸 "추가 확인 필요" 고정   | PR #76 ReportAgent 틀로 `GET /api/briefing?date&scope` → 상위 결함·원인 후보·권고 1~2문장. 없으면 템플릿 유지 |
| B2  | TASK 알림 "작업 당시 담당자" (FR-24·25) | `/api/shifts`는 있으나 `TaskOut`에 담당자 없음 | `TaskOut.assignee_at_time: {user_id, name} \| null` 추가, 또는 프론트가 shifts로 계산 — 어느 쪽인지 결정      |
| B3  | 보고서 파일 내려받기 (FR-17)            | 브라우저 인쇄(→PDF 저장)                       | 인쇄로 충족으로 볼지, `GET /api/reports/{id}/download?format=pdf\|docx`를 줄지 결정                           |
| B4  | 새 결과·호출 알림                       | `since_id`·`/api/calls` 폴링                   | 트래픽이 문제면 SSE(`GET /api/events`). 지금은 요청 아님                                                      |

### C. 서버에 이미 있음 — 프론트 숙제 (소민)

- `GET /api/stats`의 `basis=final`·`line_code`·`process_id`·`user_id`·`by_process` 구현 완료. 프론트 `getStats`는 아직 `date_from/date_to`만 보냄 → RH/LH 그래프 작업 때 서버 집계로 전환.
- 현장 지식·공지 번역, 근무 예정, 비밀번호 변경, `/api/users/names`, 보고서 6종·초안 저장, 작업자 언어 서버 저장, 세션 만료 — 모두 연결됨.

### D. 요구사항 문서와 어긋남 [확인 필요]

- **오디오·센서 채널 삭제**(11-05 사용자 결정, 상세 보기 탭 제거) ↔ REQUIREMENTS_v2 FR-02·FR-16. 문서를 "이미지 단일 채널 최종"으로 고칠지 결정 필요.
- 심각도 자동 판정 제외는 FR-04와 일치 — 추가 요청 없음.

## 14. 공정 체계를 RH / LH 로 전환 — 「라인」 관련 전부 (2026-11-06, 소민) — 백엔드 변경 필요

### 결정 (11-06, 소민)

- 실제 공장의 공정은 **RH / LH 두 개**다. 기존 「A/B라인 × 1~3공정」 체계(공정 6개)를 없애고 **공정 = RH·LH** 로 바꾼다. **「라인」이라는 개념·단어는 화면·API·데이터 어디에도 남기지 않는다.**
- 판정(세트)이 어느 공정 것인지는 **부품의 좌우 타입(side)으로 자동** 결정한다. 사람이 고르지 않는다.
- 작업자는 **RH 또는 LH 하나**만 담당한다(관리자는 전체). 담당 배정: **RH = 김길동(20240001)·크리스티나(20240002), LH = 박수진(20240003)·독고수진(20240004)**.
- side 정의: 김대호 v7 데이터 패키지(노션 11/6 아카이빙) `part_groups_v7.csv`(부품 1,595행)·`dataset_v7_master.csv`(사진 7,628행)의 `side` 열. **RH = 대호 아이폰13(4차~) + 성우 13 Pro(2·3차), 나머지·폐기장 = LH.** 두 파일 모두 같은 값이고 part_no 당 side 는 하나. 소민 PC 사본 `D:\data\dataset_v7_manifests\`.
- 순서: **백엔드가 공정 테이블·판정 배정·담당 검증을 바꿔 머지하면 → 프론트가 받아서 아래 화면 전부를 한 번에 수정.** 그전까지 프론트는 손대지 않고(11-06 사용자 지시), 관리자 통계의 RH/LH 비드 그래프만 `src/pages/partSideTable.ts`(part_no→side 표)로 먼저 보여 준다(11-06 머지).

### 11-09 진행 (소민) — 백엔드를 기다리지 않고 프론트 먼저 전환

- 사용자 결정(11-09): 판정의 좌우는 **부품표(partSide.ts, v7 part_groups)** 가 기준이고, 담당·필터용 공정은 **A라인 = RH, B라인 = LH** 로 맞춘다(`frontend/src/pages/side.ts`). 백엔드가 공정 code(R1)·side(R3)를 주면 이 파일과 `InspectionQuery.line_code`(R7) 자리만 바꾼다.
- 데이터도 그 기준에 맞춤(11-09, 소민 PC 실서버 DB): 라인 기준으로는 19건이 전부 A1·A2(=RH)였는데 부품표로는 갤럭시 6건(W-49·52·54·60·63·66)이 LH 라서, 그 6건의 `inspection.process_id` 를 B1(=4)로 옮김. 결과: `line_code=B` 6건, 박수진(LH) TASK 4건 = 전부 갤럭시, 관리자 통계 RH 13·LH 6 세트와 이력 표기가 일치. 시연 도착(DemoControls)도 **고른 공정의 좌우와 같은 부품만** 보낸다. v5 40세트 = RH 27 · LH 10(갤럭시) · 미분류 3(`galaxy5-5+6`, `galaxy5-95+96`, `iphone5-3b+4` — 공정 라인으로 추정).
- 적용: 공통 모델 `where`(=RH/LH), 상단 담당 칩·설정 패널, 분석 결과 머리글·고정 띠, 판정 이력 「공정」 열·필터(서버 `line_code` 로 전송), 관리자 통계 「공정: 전체/RH/LH」 셀렉트 하나(1~3공정 셀렉트 제거)·판정 현황 RH/LH·문구, 작업자 통계 「내 담당 RH」, 근무자 관리(담당 열·상세·계정 추가·담당 수정 = RH/LH 라디오, 캘린더 범례), 보고서·현장 지식·운영 관리 라벨, 사전(「라인」 키 10개 정리·새 문구 6개).
- 남은 것: 연속 도착(`/api/stream/start`)은 서버가 부품을 고르므로 공정 좌우와 어긋날 수 있음(R2) · 보고서 생성 API 가 `process_id` 하나만 받아 **side 당 첫 공정 id 로 보낸다**(R8 전까지 그 공정만 집계됨) `[확인 필요]` · 시연 샘플 RH/LH 재선정(R10) · 미리보기(FinalHtml·DemoArrival)의 라인 표기 · README/BACKEND_SHARE 문구.

### 백엔드 요청

| #   | 항목                                                                          | 지금                                                                                                 | 요청                                                                                                                                                                                                                                           |
| --- | ----------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| R1  | 공정 테이블 · `GET /api/processes`                                            | `process(line_code A/B, process_no 1~3)` 6행. `ProcessOut {process_id, line_code, process_no, name}` | **2행만**: `{process_id, code: "RH" \| "LH", name}`. `line_code`·`process_no` 는 없앤다. 시드와 기존 DB 따라잡기 SQL 포함. process_id 값(예: 1=RH, 2=LH)은 백엔드가 정해 알려 주면 프론트가 맞춘다                                             |
| R2  | 판정 생성 `POST /api/inspections` · 스트림 `/api/stream/*`                    | `{sample_id, process_id}`                                                                            | `process_id` 는 **생략 가능**(주면 무시해도 됨). 서버가 `sample_id`(`field/<part_no>`)의 side 로 공정을 정한다. side 표(part_no→RH/LH)는 백엔드가 보관(`part_groups_v7.csv` 에서 추출). 표에 없는 부품은 422                                   |
| R3  | `InspectionOut`                                                               | `process_id` 만                                                                                      | `side: "RH" \| "LH"` 를 함께 준다(= 공정 code). 프론트는 받으면 `partSideTable.ts` 를 지운다                                                                                                                                                   |
| R4  | 사용자 담당 `users.process_ids` · `PATCH /api/users/{id}` · `POST /api/users` | 여러 공정 선택 가능                                                                                  | **작업자는 길이 1**(RH 또는 LH), 둘 이상·빈 값이면 422. 관리자는 지금처럼 전체(빈 배열). `UserOut.process_ids` 모양은 유지                                                                                                                     |
| R5  | TASK · 도착 알림 · 관리자 호출                                                | `process_id` 기준                                                                                    | 그대로(공정이 RH/LH 로 좁혀질 뿐). 기존 TASK·호출의 process_id 는 따라잡기 SQL 로 그 판정의 side 에 맞춰 옮긴다                                                                                                                                |
| R6  | `GET /api/stats`                                                              | `line_code`·`process_id`·`user_id`·`by_process`                                                      | `line_code` 삭제. `process_id`(=RH/LH)·`user_id`·`by_process` 유지하고 `by_process[].code` 추가. **비드별 집계** `by_bead: [{process_id, bead_no 1~5, normal, defect, hold}]` 추가(기간이 길면 프론트 `beads[]` 1,000건 집계로는 못 버틴다)    |
| R7  | `GET /api/inspections` 필터(11-06 A2)                                         | `line_code`(A/B) 추가됨                                                                              | `line_code` 는 삭제하고 `process_id`(RH/LH)만 남긴다. 나머지(`final_judge`·`action_status`·`code`·날짜)는 그대로                                                                                                                               |
| R8  | 보고서 `POST /api/reports/*` `process_id`                                     | 라인·공정 6개 중 선택                                                                                | `process_id` 는 RH/LH. 보고서 본문·구역 문구의 「A라인 2공정」 같은 표기는 공정 `code` 로(「RH」). 인수인계 03 반복 결함의 공정 표시도 같다                                                                                                    |
| R9  | 시드 계정                                                                     | 작업자 4명 = A1·2 / A3 / B1 / B2·3                                                                   | **RH = 20240001 김길동 · 20240002 크리스티나, LH = 20240003 박수진 · 20240004 독고수진** (11-06 사용자 확정). `seed.py` 와 따라잡기 SQL 둘 다                                                                                                  |
| R10 | 시연 도착 샘플(`DEMO_OK`·`DEMO_NG`, 프론트 `demoSamples.ts`)                  | side 무관 8세트                                                                                      | 백엔드 작업 아님 — 프론트가 R3 뒤 RH·LH 각 정상·결함 2세트씩으로 재선정(실측 필요)                                                                                                                                                             |
| R11 | 데이터                                                                        | v5(40세트, 소민 PC)                                                                                  | RH/LH 를 실제로 쓰려면 v7 분할 기준 추출 이미지(`dataset_v7`, 10GB — ncloud `/data/kdh/field_cls/dataset_v7` 또는 대호 로컬)가 시연 서버에 필요 `[확인 필요: 반입 방법]`. v5 40세트도 part_no 가 v7 표에 있어 side 는 바로 나온다(RH 28·LH 12) |

### 프론트 수정 목록 (백엔드 완료 뒤 · 소민) — 「라인」 언급 전수 조사 결과

11-06 기준 코드 25파일 약 170곳 + 사전 키 30여 개. 전부 바꾼다.

| 화면 · 파일                                                                         | 지금                                                                                                                                                        | 바꿀 것                                                                                                                                                         |
| ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 공통 모델 `result-model.ts` · `taskFeed.ts` · `AppLayout.tsx` · `SettingsPanel.tsx` | `Record_.line/proc/where`(「A라인 2공정」), 상단 담당 칩 「A라인 1·2공정」, 설정 패널 담당 표시                                                             | `Record_.side`·`where = "RH"`. 담당 칩·설정 담당 = 「RH」/「LH」/「전체」                                                                                       |
| 분석 결과 `ResultPage.tsx` · `ResultDetail.tsx`                                     | 머리글 「W-49 · A라인 2공정 · 날짜」, 세트 배너, 고정 띠, 처리 중 띠, 상세 보기 머리글, 유사 사례 태그 「A라인」                                            | 전부 「RH」/「LH」. 「담당 공정의 판정 기록…」 문구는 유지(공정 = RH/LH)                                                                                        |
| 판정 이력 `HistoryPage.tsx`                                                         | 「라인」 열, 라인 필터(전체/A/B), CSV 열 「라인」, 선택 항목 보고서 생성 범위                                                                               | 열·필터 → 「공정」(전체/RH/LH), 서버 필터 `process_id`. CSV 열 이름 「공정」                                                                                    |
| 작업자 통계 `WorkerDashboardPage.tsx`                                               | 범위 문구 「내 담당 A라인 1·2공정」, 오늘의 브리핑 「A라인 2공정의 결함 작업…」                                                                             | 「내 담당 RH」, 브리핑 「RH 공정의 결함 작업…」. (「불량 발생 탐지 라인」 섹션은 11-06 삭제 완료)                                                               |
| 관리자 통계 `DashboardPage.tsx` · `Charts.tsx`                                      | 라인 셀렉트(전체/A/B) + 공정 셀렉트(전체/1/2/3), 판정 현황 라인 선택(전체/A/B), 요약 레일 「전체 라인 · 전체 공정」, 호출 목록 「A라인 1공정」, 브리핑 문구 | 셀렉트 하나 「공정: 전체/RH/LH」. 판정 현황 선택도 RH/LH. `BeadQuality` 는 서버 `side`(R3)·`by_bead`(R6)로 전환하고 `partSideTable.ts` 삭제. 문구 「전체 공정」 |
| 근무자 관리 `WorkersPage.tsx`                                                       | 「담당 라인·공정」 열(「A라인 1·2공정」), 담당 편집 = 라인 셀렉트 + 공정 체크박스 격자, 계정 추가 폼, 근무 캘린더 「A라인」「B라인」 범례                   | 열 「담당 공정」 = RH/LH. 편집·계정 추가 = **RH/LH 라디오 1개**(관리자는 전체 고정). 캘린더 범례 RH/LH                                                          |
| 보고서 `ReportsPage.tsx` · `ReportForm.tsx` · `reportTemplates.ts`                  | 작성 조건 「라인·공정」 셀렉트(6개), 대표 사례 표 「라인·공정」 열, 보고서 본문 템플릿 「공정별 품질 현황」·「발생 공정」                                   | 셀렉트 RH/LH, 열·템플릿 「공정」 = RH/LH                                                                                                                        |
| 현장 지식 `KnowhowPage.tsx`                                                         | 「라인·공정」 필터, 관련 작업 카드의 「A라인 1공정」, 상세 「라인·공정」 항목                                                                               | 필터·항목 「공정」 = RH/LH/공정 공통                                                                                                                            |
| 운영 관리 `OpsPage.tsx`                                                             | 호출 표 「작업 / 공정」의 「A라인 1공정」, 공지 예시 문구 「A라인 2공정 와이어 교체…」                                                                      | 「RH」. 예시 문구 「RH 공정 와이어 교체…」                                                                                                                      |
| 시연 `DemoControls.tsx` · `DemoArrival.tsx` · `demoSamples.ts`                      | 「담당 외 공정 결함」 옵션이 라인 기준, 도착 문구 「A라인 1공정」                                                                                           | 공정 자동(R2). 「담당 외 공정」 = 반대쪽 side 세트. 목록 재선정(R10)                                                                                            |
| 인수인계 팝업 `HandoffSummary.tsx` · 알림 `Notifications.tsx` · `TaskPanel.tsx`     | 「담당 공정」 범위 문구, 알림의 공정 표기                                                                                                                   | RH/LH 표기                                                                                                                                                      |
| 사전 `i18n/dict.ts`                                                                 | 「라인」「담당 라인」「전체 라인」「라인·공정」「라인·공정별 품질 현황」 등 30여 키                                                                         | 「라인」이 든 키 전부 삭제하고 「공정」 키로 통일(5개 언어 번역 다시)                                                                                           |
| 모의 API `preview/mock-api.cjs` · 최종 HTML 브리지 `final-html/api-bridge.ts`       | processes 6개, 라인 문자열                                                                                                                                  | processes 2개(RH/LH), 브리지의 라인 변환 제거                                                                                                                   |
| 문서                                                                                | `README.md`·`BACKEND_SHARE` 의 라인·공정 설명, 시연 시나리오                                                                                                | RH/LH 로 갱신                                                                                                                                                   |

### 검증 기준

- 프론트 코드·사전에서 `라인`·`line_code`·`process_no` 검색 결과 0건(`final-html/runtime.js`·`prototype/` 는 생성물·원본이라 제외).
- 실서버: 작업자(RH)로 로그인 → 분석 결과·이력·통계·상단 칩이 모두 「RH」, LH 세트 도착은 알림 없음. 관리자 통계 공정 셀렉트 RH/LH. 근무자 관리에서 담당을 LH 로 바꾸면 재로그인 뒤 반영.
- `GET /api/processes` 2행, `GET /api/inspections?process_id=<RH>` 가 RH 세트만.

## 5. 확인 필요 (프론트가 임의로 정한 것)

- ~~통계는 서버가 모델 판정(status) 기준이라 화면도 그렇게 센다~~ → 10-26 팀 결정으로 **확정 판정**(작업자 최종 판정, 없으면 모델 판정) 기준. 화면이 세는 칸은 이미 그렇게 세고, 서버 `/api/stats`는 4절의 `basis=final` 반영 대기. 그때까지 두 숫자가 다를 수 있다.
- 보고서 생성·조회는 관리자만(reports.py 잠정). 작업자 열람이 필요한지 확인.
