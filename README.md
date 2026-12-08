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

[![RWMS 시연 영상 재생](assets/demo-video.jpg)](https://youtu.be/WAv8som8Klw)

### 문제 배경

현장에서 직접 물어보고 찾은 문제

| 관찰 | 현재 방식 | 문제 |
|---|---|---|
| 용접 후 품질 검사 | 작업자가 눈으로 확인함 | 보는 사람과 그날 상태에 따라 판정이 달라짐 |
| 숙련자 노하우 | 말로 전함 | 기록이 남지 않고, 외국인 작업자에게는 전하기 어려움 |
| 품질 보고 | 따로 쓰지 않음 | 불량 데이터가 쌓이지 않아 무엇을 고칠지 근거가 없음 |

### 목표

- 육안에 의존하던 용접 외관 검사를 사진 판정으로 보조, 판정과 조치 기록화
- 숙련자 노하우를 언어가 다른 작업자도 볼 수 있게 축적
- 축적된 기록으로 품질 보고서 초안 생성, 불량 데이터를 개선 근거로 활용

### 해결 방법

1. 부품 1개의 비드 사진 5장을 모델이 판정, 결함 종류별 확률과 기준 초과 여부 표시
2. 작업자가 판정을 확인·수정하고 조치 메모 작성. 음성 입력 지원, 읽는 사람의 언어로 번역
3. 같은 결함의 과거 조치와 현장 지식 검색
4. 기간·공정 선택 시 DB 집계로 보고서 초안 생성. LLM은 문장 다듬기만 담당 (판정에는 미사용)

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
- **React 19**: UI
- **TypeScript**: 정적 타입
- **Vite**: 번들링, 개발 서버
- **React Router**: 화면 라우팅, 역할별 접근 제어

### Backend & Database
- **FastAPI**: 판정, 조치, 보고서, 통계 API
- **SQLAlchemy 2**: ORM
- **PostgreSQL + pgvector**: 판정 기록과 임베딩 벡터를 한 DB에 저장 (별도 벡터 DB 없음)

### AI
- **Ultralytics YOLO**: 비드 위치 검출, 잘라낸 영역의 결함 분류
- **sentence-transformers (multilingual-e5)**: 유사 사례·현장 지식 검색용 임베딩
- **OpenAI API**: 번역, 음성 전사, 보고서 문장 다듬기 (판정에는 미사용)

### 개발 도구
- **pytest**: 백엔드 API 테스트
- **ruff**: Python 린트, 포맷
- **oxlint, prettier**: 프론트엔드 린트, 포맷

### 배포
- **Docker Compose**: 앱, DB, 웹 서버 일괄 실행
- **Caddy**: HTTPS, 정적 파일
- **AWS EC2**: 단일 서버 운영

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

- 모델 가중치와 현장 사진은 저장소 미포함. 가중치 없이도 서버는 실행되고 판정은 「판단 보류」로 표시. `MODEL_WEIGHTS` 설정 시 실제 판정
- 서버 배포: [deploy/README.md](deploy/README.md) · API와 설정: [backend/README.md](backend/README.md) · 화면 개발: [frontend/README.md](frontend/README.md)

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
| `/dashboard` | 통계. 역할별 화면 구성 (관리자 첫 화면) | 작업자, 관리자 |
| `/reports` | 보고서 | 관리자 |
| `/process-management` | 공정 관리 (결함 임계값) | 관리자 |
| `/workers` | 작업자 관리 | 관리자 |
| `/operations` | 운영 관리 (호출, 공지) | 관리자 |

### 와이어프레임

[![RWMS 와이어프레임 — 디자인 시스템, 컴포넌트, 라이트, 다크, 모바일](assets/figma-overview.png)](https://www.figma.com/design/gpghvSs4Fl20PXJEUk0e2z/RWMS?node-id=306-6655)

↑ [Figma](https://www.figma.com/design/gpghvSs4Fl20PXJEUk0e2z/RWMS?node-id=306-6655)

---

## 아키텍처

![RWMS 아키텍처 — 화면, API 연결, 라우터, 서비스, 모델 · DB · OpenAI](assets/architecture.png)

- 배포 구성: 브라우저(React) → Caddy(HTTPS) → FastAPI. 서버 한 대에서 Docker Compose로 실행
- 판정 모델은 서버 안에서 실행, 기록과 벡터는 한 DB(PostgreSQL + pgvector)에 저장
- 외부 LLM(OpenAI)은 번역, 음성 전사, 보고서 문장 다듬기에만 사용
- 공유 드라이브 사진 수신함으로 들어온 사진도 같은 판정 경로를 거침

### 시나리오별 흐름

**① 판정** — 비드 사진 5장 → 모델 분류 → DB 저장 → 화면 표시

![① 판정 흐름](assets/flow-1-judge.png)

**② 조치** — 음성 메모 → 글로 전사 → 조치 기록 저장, TASK 확인 처리

![② 조치 흐름](assets/flow-2-action.png)

**③ 유사 사례** — 현장 지식을 벡터로 저장 → 같은 결함의 가까운 사례 Top 3 검색

![③ 유사 사례 흐름](assets/flow-3-similar.png)

**④ 보고서** — DB 집계 → 근거 지식 선택 → LLM 문장 다듬기 → 근거 검사 후 초안

![④ 보고서 흐름](assets/flow-4-report.png)

---

## 데이터베이스 설계

![RWMS ERD — 테이블 19개의 컬럼, 타입, PK · FK · UK, NOT NULL](assets/erd.png)

- 테이블 19개, 컬럼 168개. 그림을 누르면 원본 크기로 열림
- ERD 원본: [docs/erd.mmd](docs/erd.mmd) · 컬럼 설명과 설계 이유: [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)

---

## 결과 및 개선 효과

| 항목 | Before | After |
|---|---|---|
| 품질 검사 | 작업자 육안 검사, 기록 없음 | 사진 5장 자동 판정, 판정·조치 기록 |
| 노하우 전달 | 구두 전달 | 현장 지식 DB화, 4개 언어 번역, 유사 사례 검색 |
| 품질 보고 | 작성하지 않음 | 기간·공정 선택 시 보고서 5종 초안 생성 |

### 모델 성능

| 모델 | 검증 조건 | 결과 |
|---|---|---|
| 현장 결함 분류 (YOLO26s-cls, 결함 4종 + 정상) | 검증 1,205장 (결함 351 · 정상 854), 판정 기준 0.80, 3회 학습 평균 | **Recall 80.1% · Precision 97.1% · F1 0.878 · Accuracy 93.5%** (미검 69.7장 · 과검 8.3장) |
| 같은 모델, 판정 기준 0.40 | 같은 검증 1,205장 | Recall 85.3% · Precision 94.9% · F1 0.898 · Accuracy 94.4% (미검 51.7장 · 과검 16.0장) |
| 비드 위치 검출 (YOLO11n, v4 → v9) | 사람이 비드를 표시한 사진 70장, 3회 학습 평균 | 평균 IoU **0.9094 → 0.9215** |
| Intel 데이터 결함 9종 분류 (YOLO11x-cls, 초기 실험) | 검증 15,355장, 용접 배치 단위 5분할, 판정 기준 0.80, 3회 학습 | macro F1 **0.9485 ± 0.0014** · mAP 0.9750 · 이상 탐지 ROC-AUC 0.9976 |
| 추론 속도 (YOLO26s-cls) | CPU 2스레드 | 사진 1장당 약 0.71초 |

- Recall · Precision · F1 · Accuracy는 결함/정상 2분류 기준. 미검 = 결함을 정상으로 판정, 과검 = 정상을 결함으로 판정
- 현장 모델 수치는 검증셋 기준. 시험셋은 11월 24일 해체, 독립 시험 점수 없음 ([모델 설명서](model/field_cls_v11_811_Bocaug2nocrop_1127/README.md))

### 학습 데이터

현장 사진 13차 20,040장 수집, 14,233장(부품 약 2,900개) 라벨링. 학습 9,873장 · 검증 1,205장, 부품 단위 분할.

| 클래스 | 정상 | 기공 | 용락 | 크레이터 균열 | 과볼록 |
|---|---:|---:|---:|---:|---:|
| 학습 장수 | 7,475 | 1,045 | 640 | 612 | 101 |
| 비율 | 75.7% | 10.6% | 6.5% | 6.2% | 1.0% |

### 서비스 성능

| 항목 | 측정 조건 | 결과 |
|---|---|---|
| 새 판정 조회 | 모의 사용자 200명, 조회 프로세스 분리 전 → 후 | 중앙값 **1.2초 → 0.33초** (−72.5%), 95% 응답 4.3초 → 1.0초 |
| 판정 이력 목록 | 기록 200건, 기준을 넘은 결함만 전송 | 응답 **0.44초 → 0.19초**, 크기 1,422KB → 308KB (−78.3%) |
| 테스트 | 백엔드 pytest | 테스트 함수 260여 개 (매개변수 포함 약 360건) |

---

## 향후 계획

- 현장 카메라 설치 + 촬영 자동화 (현재는 수동)
- 제품 로트번호 ↔ ERP/MES 연결
- 불량 데이터를 통한 공정 피드백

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

<div align="center">
<table>
<tr>
<td align="center" width="240"><a href="https://github.com/ho9280"><img src="https://github.com/ho9280.png?size=200" width="100" height="100" alt="김대호" /><br /><b>김대호</b></a><br />모델 · 데이터셋<br /><sub>결함 분류 · 비드 검출 모델<br />데이터셋 분할, 실험 관리</sub></td>
<td align="center" width="240"><a href="https://github.com/su9940-cmd"><img src="https://github.com/su9940-cmd.png?size=200" width="100" height="100" alt="김광수" /><br /><b>김광수</b></a><br />백엔드 · DB · 서버 배포<br /><sub>FastAPI 서버, DB 설계<br />AWS 배포, 부하 시험</sub></td>
<td align="center" width="240"><a href="https://github.com/P-sujinnn"><img src="https://github.com/P-sujinnn.png?size=200" width="100" height="100" alt="박수진" /><br /><b>박수진</b></a><br />프론트엔드<br /><sub>보고서 · 작업자 관리 화면<br />분석 결과 화면, 다국어</sub></td>
</tr>
</table>
<table>
<tr>
<td align="center" width="240"><a href="https://github.com/ssom521"><img src="https://github.com/ssom521.png?size=200" width="100" height="100" alt="김소민" /><br /><b>김소민</b></a><br />프론트엔드<br /><sub>분석 결과 · 통계 화면<br />공통 레이아웃, API 연동</sub></td>
<td align="center" width="240"><a href="https://github.com/ssw-kr"><img src="https://github.com/ssw-kr.png?size=200" width="100" height="100" alt="신성우" /><br /><b>신성우</b></a><br />백엔드 · QA<br /><sub>음성 메모(STT) · 메모 번역 API<br />보고서 · 공지 API, 백엔드 테스트<br />통합 QA, 현장 데이터 수집</sub></td>
<td align="center" width="240"><img src="assets/avatar-placeholder.svg" width="100" height="100" alt="김다혜" /><br /><b>김다혜</b><br />외부 컨택 · 문서 관리<br /><sub>업체 컨택, 현장 조사<br />노션 운영, 발표 자료</sub></td>
</tr>
</table>
</div>

---

## 데이터 · 라이선스

| 대상 | 라이선스 | 비고 |
|---|---|---|
| [Intel Robotic Welding Multimodal Dataset](https://huggingface.co/datasets/IntelLabs/Intel_Robotic_Welding_Multimodal_Dataset) | [Intel Research Use License Agreement](https://huggingface.co/datasets/IntelLabs/Intel_Robotic_Welding_Multimodal_Dataset/blob/main/LICENSE) | 초기 실험에 사용. 비상업 연구용, 저장소 미포함 |
| 현장 사진 · 모델 가중치 | 비공개 | 저장소 미포함 |
