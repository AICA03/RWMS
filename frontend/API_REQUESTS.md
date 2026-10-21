# 프론트 → 백엔드 API 요청 (2026-10-20, 김소민)

최종 v4-3 HTML 화면을 React로 옮기면서 **백엔드에 아직 없는 기능**을 모았다. 프론트는 아래 계약을 기준으로 이미 구현해 두었고, 서버가 404/405를 주면 "서버에 아직 없는 기능" 안내만 띄운다. 계약이 달라지면 알려 주면 프론트를 맞춘다. 기존 API는 바꾸지 않는다.

모의 구현은 `frontend/preview/mock-api.cjs`에 있다(응답 모양 참고용).

## 1. 현장 지식 수정·삭제 (FR-07)

| 요청                               | 설명                                                                                                           |
| ---------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `PATCH /api/knowhow/{knowhow_id}`  | 본인 글 또는 관리자만. body는 `KnowhowCreate`와 같음(title·content·conditions·defect_codes). 응답 `KnowhowOut` |
| `DELETE /api/knowhow/{knowhow_id}` | 본인 글 또는 관리자만. 204                                                                                     |

- `KnowhowOut`에 `author_name: str`(작성자 이름)을 넣어 주면 좋겠다. 지금은 `/api/users`가 관리자 전용이라 작업자 화면에서는 다른 작성자가 `#id`로 보인다. 같은 이유로 `ActionOut.performed_by`, `CallOut.requested_by`도 이름이 없다 → 대안: 모든 사용자가 읽을 수 있는 `GET /api/users/names` → `[{user_id, login_id, name}]`.
- `conditions` 키는 프론트가 정했다: `source`(연결 작업 `W-…`), `material`, `thickness`, `current`, `voltage`, `gas`, `other`, `situation`, `judgment`, `result`(done/unchecked/needed/waiting), `caution`. 백엔드에서 검증하거나 컬럼으로 올려도 된다.

## 2. 보고서 종류 확장 (FR-08)

원본 화면에는 5종이 있다. 지금 서버는 `quality`·`handover`만 만든다.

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

## 6. 음성 → 글 (STT, 조치 메모 받아쓰기)

분석 결과 화면의 조치 메모 칸에 「누르고 말하기」 버튼을 넣었다. 누르고 있는 동안 녹음(MediaRecorder, audio/webm)하고 떼면 아래로 보낸다.

| 요청            | 설명                                                                                                                      |
| --------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `POST /api/stt` | multipart/form-data: `audio`(webm 또는 wav 파일, 최대 60초), `lang`(기본 `ko-KR`). 응답 `{text: str, confidence?: float}` |

- 결과는 메모 칸에 받아쓰기만 하고 저장은 기존 조치 기록 저장(POST /api/inspections/{id}/actions)이 한다. 음성 원본은 서버에 보관하지 않는 것을 전제로 했다(보관하려면 알려 달라).
- 결함명(기공·스패터·언더컷·오버랩·과볼록·과용입·융합 불량·용락·크레이터 균열)과 단위(L/min, A, V, mm)가 잘 받아 적히도록 STT 쪽에 용어 사전을 넘길 수 있으면 좋겠다.
- 서버가 없으면(404/405) 화면은 크롬 내장 음성 인식(Web Speech API)으로 대신 받아 적는다. 현장 소음·전문 용어 인식률은 서버 STT 가 유리하다.

## 5. 확인 필요 (프론트가 임의로 정한 것)

- 통계는 서버가 **모델 판정(status)** 기준이라 화면도 그렇게 센다. 원본 HTML은 작업자 최종 판정 기준이었다. 어느 쪽이 맞는지 팀 확인.
- 보고서 생성·조회는 관리자만(reports.py 잠정). 작업자 열람이 필요한지 확인.
