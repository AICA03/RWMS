# RWMS — 로봇 용접 품질 이상 탐지·대응 AI 시스템

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![YOLO](https://img.shields.io/badge/Ultralytics-YOLO-111F68)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

## 한 줄 소개

용접 비드 사진으로 결함을 판정하고, 작업자의 조치와 현장 노하우를 쌓아, 누적된 기록으로 품질 보고서 초안까지 만들어 주는 **용접 품질관리 웹 시스템**입니다. (실증-03 · 광주인공지능사관학교 파이널 프로젝트 · 6인 팀)

## 문제 배경

자동차 부품 용접 현장을 방문해 확인한 문제입니다.

| 관찰 | 현재 방식 | 문제 |
|---|---|---|
| 용접 후 품질 검사 | 작업자 육안 확인 | 사람과 컨디션에 따라 판정이 달라짐 |
| 숙련자 노하우 | 구두 전달 | 기록이 남지 않고, 외국인 작업자에게 전달이 어려움 |
| 품질 보고 | 따로 작성하지 않음 | 불량 데이터가 쌓이지 않아 개선 근거가 없음 |

## 해결 방법

1. **판정** — 부품 1개의 비드 사진 5장을 분류 모델이 판정하고, 결함 종류별 확률과 기준 충족 여부를 보여 줍니다.
2. **조치** — 작업자가 판정을 확인·수정하고 조치 메모를 남깁니다. 메모는 음성으로도 입력할 수 있고, 보는 사람의 언어로 번역됩니다.
3. **유사 사례** — 같은 결함의 과거 조치와 현장 지식을 임베딩 검색으로 찾아 보여 줍니다.
4. **보고서** — 기간·공정을 고르면 DB 집계로 구역별 초안을 만들고, LLM이 문장만 다듬습니다. 판정에는 LLM을 쓰지 않습니다.

## 주요 기능

- **세트 판정**: 부품 1개 = 비드 5장. 결함 4종(기공 · 크레이터 균열 · 용락 · 과볼록)과 정상을 다중 라벨로 판정
- **공정별 결함 임계값**: 관리자가 공정(RH · LH)과 결함 종류별로 판정 기준을 조정
- **TASK · 관리자 호출**: 결함·보류 판정은 작업자 TASK로 쌓이고, 같은 공정·같은 비드에서 같은 결함이 5개 제품 연속으로 나오면 관리자에게 자동 호출
- **다국어**: 화면과 조치 메모·공지·현장 지식을 한국어 · 영어 · 인도네시아어 · 태국어로 제공, 음성 입력(STT) 지원
- **현장 지식 · 유사 사례(RAG)**: 결함 코드 1차 필터 + pgvector 임베딩 2차 검색
- **품질 보고서 5종**: 품질 현황 · 목표 대비 실적 · 변동점 · 불량·부적합 · 부적합 통보서. LLM 글은 근거 검증(없는 작업 ID · 빠진 구역)을 통과해야 채택
- **통계 · 판정 이력**: 기간·공정·결함별 집계, 필터와 CSV 내보내기
- **접근 제어**: 사번 로그인, 작업자/관리자 역할, 담당 공정 밖 데이터는 API에서도 차단
- **사진 수신함**: 공유 드라이브 폴더에 올린 휴대폰 사진을 자동으로 잘라 판정

## 기술 스택

| 영역 | 사용 기술 |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy 2 |
| Database | PostgreSQL, pgvector |
| Frontend | React 19, TypeScript, Vite |
| ML | Ultralytics YOLO(비드 검출 + 결함 분류), sentence-transformers(multilingual-e5) |
| LLM · 음성 | OpenAI API — 번역 · 음성 전사 · 보고서 문장 다듬기 |
| Infra | Docker Compose, Caddy(HTTPS), AWS EC2 |
| 품질 | pytest, ruff, oxlint, prettier |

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

- 판정 모델은 서버 안에서 돌고, 모든 기록과 벡터는 한 DB에 쌓입니다.
- 외부 LLM은 번역 · 음성 전사 · 보고서 문장 다듬기에만 씁니다.

폴더 구조:

```
├── backend/     FastAPI 앱(app/) · 스크립트(scripts/) · 테스트(tests/)
├── frontend/    React 앱(src/) · 테스트(tests/)
├── ml/          데이터셋 매니페스트 · 학습·평가 스크립트 · 실험 보고서
├── model/       배포 모델 설명과 추론 스크립트 (가중치는 포함하지 않음)
├── deploy/      Docker Compose · Caddy · 서버 배포 절차
├── docs/        요구사항 · 아키텍처 · DB 설계 · 협업 규칙
└── assets/      README 이미지
```

## 설치 및 실행

필요한 것: Python 3.10+, Node 22, Docker.

```bash
# 1) 백엔드 — DB(PostgreSQL + pgvector)를 띄우고 API 서버 실행
cp .env.example .env                 # 값 채우기 (.env 는 커밋하지 않음)
cd backend
pip install -r requirements.txt
docker compose up -d
python scripts/seed.py               # 공정 · 계정 시드
uvicorn app.main:app --reload        # http://127.0.0.1:8000/docs

# 2) 프론트엔드
cd ../frontend
npm ci
npm run dev                          # http://localhost:5173
```

- 모델 가중치와 현장 사진은 저장소에 없습니다. 가중치 없이도 서버는 뜨며 판정은 「판단 보류」로 나옵니다(`MODEL_WEIGHTS` 설정 시 실제 판정).
- 서버 한 대에 올리는 절차는 [deploy/README.md](deploy/README.md), API와 설정 상세는 [backend/README.md](backend/README.md), 화면 개발은 [frontend/README.md](frontend/README.md)에 있습니다.

테스트:

```bash
cd backend && python -m pytest tests -q
cd frontend && npm run typecheck && node --test tests/*.test.mjs
```

## 사용 예시

**분석 결과** — 부품 1개의 비드 5장을 판정하고, 결함별 점수와 기준선, 조치 메모를 한 화면에서 봅니다.

![분석 결과 화면](assets/screen-result.png)

**통계** — 기간·공정·작업자 조건으로 판정 현황, 주요 결함 유형, 관리자 호출을 봅니다.

![통계 화면](assets/screen-dashboard.png)

**보고서** — 조건을 고르면 집계로 초안을 만들고, 작성 시점의 수치로 그래프를 함께 보여 줍니다.

![보고서 화면](assets/screen-report.png)

**공정 관리** — 공정별로 결함 임계값을 조정하고, 바뀐 기준이 판정에 어떻게 보이는지 미리 봅니다.

![공정 관리 화면](assets/screen-process.png)

## 결과 및 개선 효과

| 항목 | Before | After |
|---|---|---|
| 품질 검사 | 작업자 육안, 기록 없음 | 사진 5장 자동 판정 + 판정·조치 이력 저장 |
| 노하우 전달 | 구두 | 현장 지식 DB + 4개 언어 번역 + 유사 사례 검색 |
| 품질 보고 | 작성하지 않음 | 기간·공정 선택으로 5종 보고서 초안 생성 |
| 판정 목록 응답(200건) | 1,422KB · 0.44초 | 308KB · 0.19초 (기준 초과 결함만 싣는 가벼운 목록) |

- 현장 데이터: 13차에 걸쳐 사진 20,040장 수집, 그중 14,233장(부품 약 2,900개)을 5개 클래스로 라벨링해 사용
- 자동 테스트: 백엔드 API 테스트 260여 개 함수(매개변수 포함 약 360건) · 프론트 단위 테스트
- 모델 성능 수치: <!-- TODO: 최종 시험셋 평가 뒤 기입 (미검 · 과검 기준). 팀 확정 전에는 적지 않는다. -->_최종 평가 후 기입_

## 향후 계획

- 현장 카메라 연동으로 촬영 자동화(지금은 사람이 촬영)
- 제품 로트 번호 · ERP/MES 연동
- 쌓인 불량 데이터로 공정 개선 지점 제안(2 · 3단계)

## 문서

| 문서 | 내용 |
|---|---|
| [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) | 무엇을 왜 만드는가 |
| [docs/REQUIREMENTS_v2.md](docs/REQUIREMENTS_v2.md) · [docs/USER_SCENARIOS_v2.md](docs/USER_SCENARIOS_v2.md) | 요구사항 · 사용자 시나리오 |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 시스템 구조 |
| [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) | DB 설계 |
| [docs/CONVENTION.md](docs/CONVENTION.md) · [docs/CODE_STYLE.md](docs/CODE_STYLE.md) | 협업 규칙 · 코드 스타일 |
| [docs/MODEL_EXPERIMENTS.md](docs/MODEL_EXPERIMENTS.md) · [ml/reports/](ml/reports/) | 모델 실험 기록 |

## 팀

| 담당 | GitHub |
|---|---|
| 모델 · 데이터셋 | [ho9280](https://github.com/ho9280) |
| 백엔드 · DB · 서버 배포 | [su9940-cmd](https://github.com/su9940-cmd) |
| 프론트엔드 | [P-sujinnn](https://github.com/P-sujinnn) · [ssom521](https://github.com/ssom521) |
| QA · 음성 입력 · 데이터 수집 | [ssw-kr](https://github.com/ssw-kr) |

## 데이터 · 라이선스

- 초기 실험에 쓴 Intel Robotic Welding Multimodal Dataset은 Intel Research Use License를 따르며 저장소에 포함하지 않습니다.
- 현장 사진과 모델 가중치는 저장소에 포함하지 않습니다.
