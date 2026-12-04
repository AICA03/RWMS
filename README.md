![RWMS — 로봇 용접 품질 이상 탐지·대응 AI 시스템](assets/hero.png)

# RWMS — 로봇 용접 품질 이상 탐지·대응 AI 시스템

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![YOLO](https://img.shields.io/badge/Ultralytics-YOLO-111F68)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

---

## 배포 주소 https://rwms-weld.netlify.app/

## 프로젝트 소개

용접 비드 사진으로 결함을 찾고, 작업자가 한 조치와 현장 노하우를 기록해, 쌓인 기록으로 품질 보고서 초안까지 만드는 웹 시스템.

### 시연 영상

[![RWMS 시연 영상 — 누르면 유튜브에서 열린다](https://img.youtube.com/vi/WAv8som8Klw/maxresdefault.jpg)](https://youtu.be/WAv8som8Klw)

↑ [시연영상](https://youtu.be/WAv8som8Klw)

### 문제 배경

현장에서 직접 물어보고 찾은 문제

| 관찰 | 현재 방식 | 문제 |
|---|---|---|
| 용접 후 품질 검사 | 작업자가 눈으로 확인함 | 보는 사람과 그날 상태에 따라 판정이 달라짐 |
| 숙련자 노하우 | 말로 전함 | 기록이 남지 않고, 외국인 작업자에게는 전하기 어려움 |
| 품질 보고 | 따로 쓰지 않음 | 불량 데이터가 쌓이지 않아 무엇을 고칠지 근거가 없음 |

### 목표

- 눈에 의존하던 용접 외관 검사를 사진 판정으로 돕고, 판정과 조치를 기록으로 남긴다
- 숙련자의 노하우를 언어가 다른 작업자도 볼 수 있게 쌓는다
- 쌓인 기록으로 품질 보고서 초안을 만들어, 불량 데이터를 개선 근거로 쓴다

### 해결 방법

1. 부품 1개의 비드 사진 5장을 모델이 판정하고, 결함 종류별 확률과 기준을 넘었는지 보여 준다
2. 작업자가 판정을 확인하거나 고치고 조치 메모를 남긴다. 메모는 말로도 남길 수 있고, 읽는 사람의 언어로 번역된다
3. 같은 결함에 예전에 어떻게 조치했는지와 현장 지식을 찾아 보여 준다
4. 기간과 공정을 고르면 DB 집계로 보고서 초안을 만든다. LLM은 문장만 다듬고, 판정에는 쓰지 않는다

### 주요 기능

| **세트 판정** | **통계** |
|:---:|:---:|
| 부품 1개를 비드 사진 5장으로 보여줌 | 기간, 공정, 작업자별로 판정 현황을 보여줌 |
| <img width="400" alt="분석 결과 화면" src="assets/screen-result.png" /> | <img width="400" alt="통계 화면" src="assets/screen-dashboard.png" /> |
| • 기공, 크레이터 균열, 용락, 과볼록 네 가지 결함을 한 번에 확인함<br>• 결함별 점수와 기준선을 한 화면에 보여줌<br>• 판정을 확인하거나 고치고 조치 메모를 남김 | • 판정 현황과 자주 나오는 결함을 보여줌<br>• 기간, 공정, 작업자로 좁혀 볼 수 있음<br>• 관리자 호출이 얼마나 있었는지 확인함 |
| | |
| **품질 보고서** | **공정별 결함 임계값** |
| 조건을 고르면 집계로 초안을 만듦 | 관리자가 판정 기준을 직접 바꿈 |
| <img width="400" alt="보고서 화면" src="assets/screen-report.png" /> | <img width="400" alt="공정 관리 화면" src="assets/screen-process.png" /> |
| • 품질 현황, 목표 대비 실적, 변동점, 불량·부적합, 부적합 통보서 다섯 가지를 만듦<br>• 숫자는 DB 집계로만 넣고, LLM은 문장만 다듬음<br>• LLM 글에 없는 작업 번호가 있거나 구역이 빠지면 그 글은 버림 | • 공정(RH, LH)과 결함 종류마다 기준을 따로 둠<br>• 기준을 바꾸면 판정이 어떻게 보일지 미리 보여줌<br>• 바꾼 기준은 판정 화면의 기준선에 반영됨 |

그 밖의 기능

- **TASK와 관리자 호출**: 결함이나 보류 판정은 작업자 TASK로 쌓임. 같은 공정, 같은 비드에서 같은 결함이 제품 5개 연속으로 나오면 관리자가 자동으로 호출됨
- **다국어와 음성**: 화면, 조치 메모, 공지, 현장 지식을 한국어, 영어, 인도네시아어, 태국어로 보여줌. 메모는 말로도 입력함
- **현장 지식과 유사 사례**: 결함 코드로 먼저 거르고, pgvector 임베딩 검색으로 비슷한 사례를 찾음
- **판정 이력**: 기간, 공정, 결함으로 걸러 보고 CSV로 내려받음
- **접근 제어**: 사번으로 로그인하고 작업자와 관리자 역할을 나눔. 담당 공정 밖의 데이터는 API에서도 막음
- **사진 수신함**: 공유 드라이브 폴더에 휴대폰 사진을 올리면 자동으로 잘라서 판정함

---

## 기술 스택

### Frontend
- **React 19**: 화면을 만든다
- **TypeScript**: 타입으로 실수를 줄인다
- **Vite**: 번들링과 개발 서버
- **React Router**: 화면 경로를 나누고 역할에 따라 접근을 막는다

### Backend & Database
- **FastAPI**: 판정, 조치, 보고서, 통계 API
- **SQLAlchemy 2**: ORM
- **PostgreSQL + pgvector**: 판정 기록과 임베딩 벡터를 한 DB에 둔다. 벡터 DB를 따로 쓰지 않는다

### AI
- **Ultralytics YOLO**: 비드 위치를 찾고, 잘라낸 영역에서 결함을 분류한다
- **sentence-transformers (multilingual-e5)**: 유사 사례와 현장 지식을 찾을 때 쓰는 임베딩
- **OpenAI API**: 번역, 음성 전사, 보고서 문장 다듬기에 쓴다. 판정에는 쓰지 않는다

### 개발 도구
- **pytest**: 백엔드 API 테스트
- **ruff**: Python 린트와 포맷
- **oxlint, prettier**: 프론트엔드 린트와 포맷

### 배포
- **Docker Compose**: 앱, DB, 웹 서버를 한 번에 띄운다
- **Caddy**: HTTPS와 정적 파일
- **AWS EC2**: 서버 한 대로 운영한다

---

## 설치 및 실행 방법

필요한 것: Python 3.10+, Node 22, Docker.

### 1. 저장소 클론
```bash
git clone https://github.com/AICA03/RWMS.git
cd RWMS
```

### 2. 환경 변수 설정
```bash
cp .env.example .env                 # 값 채우기 (.env 는 커밋하지 않음)
```

### 3. 백엔드 실행
```bash
cd backend
pip install -r requirements.txt
docker compose up -d                 # PostgreSQL + pgvector
python scripts/seed.py               # 공정 · 계정 시드
uvicorn app.main:app --reload        # http://127.0.0.1:8000/docs
```

### 4. 프론트엔드 실행
```bash
cd frontend
npm ci
npm run dev                          # http://localhost:5173
```

### 5. 테스트
```bash
cd backend && python -m pytest tests -q
cd frontend && npm run typecheck && node --test tests/*.test.mjs
```

- 모델 가중치와 현장 사진은 저장소에 없다. 가중치가 없어도 서버는 뜨고, 판정은 「판단 보류」로 나온다. `MODEL_WEIGHTS`를 설정하면 실제로 판정한다
- 서버 한 대에 올리는 방법은 [deploy/README.md](deploy/README.md), API와 설정은 [backend/README.md](backend/README.md), 화면 개발은 [frontend/README.md](frontend/README.md)에 적어 두었다

---

## 폴더 구조

```
RWMS/
├── backend/     FastAPI 앱(app/) · 스크립트(scripts/) · 테스트(tests/)
├── frontend/    React 앱(src/) · 테스트(tests/)
├── ml/          데이터셋 매니페스트 · 학습·평가 스크립트 · 실험 보고서
├── model/       배포 모델 설명과 추론 스크립트 (가중치는 포함하지 않음)
├── deploy/      Docker Compose · Caddy · 서버 배포 절차
├── docs/        요구사항 · 아키텍처 · DB 설계 · 협업 규칙
└── assets/      README 이미지
```

---

## 화면 구성

| 경로 | 화면 | 권한 |
|------|------|------|
| `/login` | 로그인 | 누구나 |
| `/result` | 분석 결과. 판정 확인, 조치 메모, TASK (작업자 첫 화면) | 작업자, 관리자 |
| `/history` | 판정 이력 | 작업자, 관리자 |
| `/knowhow` | 현장 지식 | 작업자, 관리자 |
| `/dashboard` | 통계. 역할에 따라 화면이 다르다 (관리자 첫 화면) | 작업자, 관리자 |
| `/reports` | 보고서 | 관리자 |
| `/process-management` | 공정 관리 (결함 임계값) | 관리자 |
| `/workers` | 작업자 관리 | 관리자 |
| `/operations` | 운영 관리 (호출, 공지) | 관리자 |

### 화면 설계

[![RWMS 화면 설계 — 디자인 시스템, 컴포넌트, 라이트, 다크, 모바일](assets/figma-overview.png)](https://www.figma.com/design/gpghvSs4Fl20PXJEUk0e2z/RWMS?node-id=306-6655)

↑ [Figma](https://www.figma.com/design/gpghvSs4Fl20PXJEUk0e2z/RWMS?node-id=306-6655)

---

## 아키텍처

![작동 흐름](assets/workflow.png)

```mermaid
flowchart LR
    U[브라우저<br/>React] -->|HTTPS| C[Caddy]
    C --> A[FastAPI]
    A --> M[판정 모델<br/>YOLO 검출 · 분류]
    A --> D[(PostgreSQL<br/>+ pgvector)]
    A --> E[임베딩<br/>multilingual-e5]
    A -->|번역 · 전사 · 문장| O[OpenAI API]
    G[공유 드라이브<br/>사진 수신함] --> A
```

- 판정 모델은 서버 안에서 돌고, 기록과 벡터는 모두 한 DB에 쌓인다
- 외부 LLM은 번역, 음성 전사, 보고서 문장 다듬기에만 쓴다

---

## 데이터베이스 설계

주요 테이블이 어떻게 이어지는지 그린 것이다. 컬럼과 설계 이유는 [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)에 적어 두었다.

```mermaid
erDiagram
    WELD_SAMPLE ||--o{ INSPECTION : "사진 5장 세트"
    PROCESS ||--o{ INSPECTION : "공정별 판정"
    INSPECTION ||--o{ INSPECTION_DEFECT : "결함별 확률"
    INSPECTION ||--o| TASK : "결함·보류일 때"
    INSPECTION ||--o{ ACTION_RECORD : "조치 메모"
    ACTION_RECORD ||--o{ ACTION_RECORD_TRANSLATION : "번역"
    APP_USER ||--o{ ACTION_RECORD : "작성"
    PROCESS ||--o{ PROCESS_DEFECT_THRESHOLD : "결함 임계값"
    PROCESS ||--o{ SUPERVISOR_CALL : "관리자 호출"
    APP_USER ||--o{ KNOWHOW : "작성"
    KNOWHOW ||--o{ KNOWHOW_PHOTO : "사진"
    PROCESS ||--o{ REPORT : "보고서"
    APP_USER ||--o{ NOTICE : "공지"
```

---

## 결과 및 개선 효과

| 항목 | Before | After |
|---|---|---|
| 품질 검사 | 작업자가 눈으로 보고, 기록은 남지 않았다 | 사진 5장을 자동으로 판정하고, 판정과 조치를 기록으로 남긴다 |
| 노하우 전달 | 말로 전했다 | 현장 지식을 DB에 쌓고, 4개 언어로 번역하고, 비슷한 사례를 찾아 준다 |
| 품질 보고 | 쓰지 않았다 | 기간과 공정을 고르면 보고서 5종의 초안이 나온다 |
| 판정 이력 화면 로딩(200건 기준) | 1,422KB, 0.44초 | 308KB, 0.19초. 목록에는 기준을 넘은 결함만 보내도록 줄였다 |

- 현장 사진을 13차에 걸쳐 20,040장 모았고, 그중 14,233장(부품 약 2,900개)에 5개 클래스로 라벨을 붙여 썼다
- 백엔드 API 테스트 함수가 260여 개 있고(매개변수까지 세면 약 360건), 프론트에는 단위 테스트가 있다
- 모델 성능 수치: <!-- TODO: 최종 시험셋 평가 뒤 기입 (미검 · 과검 기준). 팀 확정 전에는 적지 않는다. -->_최종 평가 뒤에 적는다_

---

## 향후 계획

- 현장 카메라를 붙여 촬영을 자동으로 한다 (지금은 사람이 찍는다)
- 제품 로트 번호와 ERP/MES를 연결한다
- 쌓인 불량 데이터로 공정에서 고칠 곳을 제안한다

---

## 문서

| 문서 | 내용 |
|---|---|
| [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) | 무엇을 왜 만드는가 |
| [docs/REQUIREMENTS_v3.md](docs/REQUIREMENTS_v3.md) | 요구사항 (현행, 2026-12-03) |
| [docs/REQUIREMENTS_v2.md](docs/REQUIREMENTS_v2.md) · [docs/USER_SCENARIOS_v2.md](docs/USER_SCENARIOS_v2.md) | 9월 계획 당시의 요구사항 · 사용자 시나리오 |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 시스템 구조 |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | DB 설계 |
| [docs/CONVENTION.md](docs/CONVENTION.md) · [docs/CODE_STYLE.md](docs/CODE_STYLE.md) | 협업 규칙 · 코드 스타일 |
| [docs/MODEL_EXPERIMENTS.md](docs/MODEL_EXPERIMENTS.md) · [ml/reports/](ml/reports/) | 모델 실험 기록 |

---

## 팀 정보

| 담당 | GitHub |
|---|---|
| 모델 · 데이터셋 | [ho9280](https://github.com/ho9280) |
| 백엔드 · DB · 서버 배포 | [su9940-cmd](https://github.com/su9940-cmd) |
| 프론트엔드 | [P-sujinnn](https://github.com/P-sujinnn) · [ssom521](https://github.com/ssom521) |
| QA · 음성 입력 · 데이터 수집 | [ssw-kr](https://github.com/ssw-kr) |

---

## 데이터 · 라이선스

- 초기 실험에 쓴 Intel Robotic Welding Multimodal Dataset은 Intel Research Use License를 따르고, 저장소에는 넣지 않았다
- 현장 사진과 모델 가중치도 저장소에 넣지 않았다
