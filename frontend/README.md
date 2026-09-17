# FP 프론트엔드

React + TypeScript + Vite 초기 개발 환경 (2026-09-17).
공통 뼈대(로그인 보호, 상단 바, 좌측 메뉴, 화면 이동)까지 있습니다. 각 업무 화면과 API 연동은 아직 구현하지 않았습니다.

## 준비

- Node.js 22.22.3 (버전 관리 도구 사용 시 `.nvmrc` 참고)
- npm 10.9.8
- 저장소 루트의 AGENTS.md, CONVENTION.md 및 요구사항 문서를 먼저 확인합니다.

## 처음 실행 (Windows PowerShell)

FP 저장소를 내려받은 후 저장소 루트에서 실행합니다.

```powershell
cd frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

터미널에 표시된 로컬 주소를 브라우저에서 엽니다. 기본 주소는 http://localhost:5173 입니다.
이미 `.env`가 있다면 복사 명령은 생략합니다. 현재는 백엔드와 환경변수 없이도 실행됩니다.
종료하려면 터미널에서 Ctrl+C를 누릅니다.

## 명령어

- `npm run dev`: 개발 서버
- `npm run lint`: Oxlint 코드 검사
- `npm run typecheck`: TypeScript 타입 검사
- `npm run format`: Prettier 자동 포맷
- `npm run format:check`: 포맷 검사
- `npm run build`: 타입 검사 및 배포 파일 생성 (`dist/`)
- `npm run preview`: 빌드 결과 로컬 확인 (먼저 build 실행)

## 파일 구조

- `src/main.tsx`: React 시작점
- `src/App.tsx`: 화면 이동 규칙(라우트) 정의
- `src/index.css`: 프로토타입(v9) 디자인 토큰(색·간격)과 전역 기본 스타일
- `src/layouts/AppLayout.tsx`: 공통 뼈대. 상단 바(사용자·알림·로그아웃)와 좌측 메뉴
- `src/pages/`: 화면 단위 컴포넌트. 파일 하나가 화면 하나 (`DashboardPage.tsx` 등)
- `src/auth/`: 목 로그인 세션과 로그인 보호(`RequireAuth`)
- `src/mocks/`: 백엔드 연결 전 사용하는 가짜 데이터
- `public/`: 그대로 배포되는 정적 파일 (favicon)
- `vite.config.ts`: 개발·빌드 설정

## 공통 규칙

- 화면 이동은 **React Router**(`react-router` 패키지)를 사용합니다. 새 화면은 `src/pages/`에 만들고 `src/App.tsx`에 경로를 추가합니다.
- 스타일은 **CSS 모듈**을 사용합니다. 컴포넌트 옆에 `이름.module.css`를 두고 `import styles from './이름.module.css'`로 씁니다. 색·간격은 `src/index.css`의 `var(--…)` 토큰을 씁니다.
- 디자인은 프로토타입(v9)을 기준으로 합니다. 공통 UI(상단 바·좌측 메뉴)는 `AppLayout`에만 있고, 각 화면은 본문만 만듭니다.
- 백엔드 API 계약은 [확인 필요]입니다. 계약 확정 전까지 `src/mocks/` 데이터를 쓰고, 확정 후 데이터 출처만 API로 바꿉니다.

## 화면 이동 규칙

| 경로         | 화면             | 비고                               |
| ------------ | ---------------- | ---------------------------------- |
| `/login`     | 로그인 (S-09)    | 로그인 성공 시 `/dashboard`로 이동 |
| `/dashboard` | 대시보드 (S-01)  | 로그인 후 첫 화면                  |
| `/result`    | 분석 결과 (S-03) |                                    |
| `/history`   | 판정 이력        |                                    |

로그인하지 않은 상태로 다른 경로에 들어가면 `/login`으로 보냅니다.
노하우·보고서 메뉴는 프로토타입과 같이 아직 진입할 수 없습니다.
시연용 계정은 로그인 화면 아래에 표시됩니다.

## 협업

- 패키지 관리 도구는 npm을 사용합니다.
- 내려받은 의존성 설치에는 `npm ci`를 사용합니다.
- 패키지를 추가할 때는 `npm install <패키지명>`을 사용하고 `package.json`과 `package-lock.json`을 함께 반영합니다.
- PR 전에 lint, format:check, build를 실행합니다.
- 작업 브랜치에서 개발하고 PR 대상은 `integration`으로 지정합니다. 최소 1인 리뷰 후 병합합니다.

## 환경변수와 데이터

`.env.example`에는 변수 이름과 빈 값 또는 공개 예시만 기록합니다.
`VITE_API_BASE_URL`은 향후 API 연동용 자리이며 현재 코드에서는 사용하지 않습니다.
`VITE_*` 값은 브라우저에 공개됩니다. API 키·비밀번호·비밀 토큰을 넣지 않습니다.
`.env*` 실제 설정, `node_modules/`, `dist/`는 커밋하지 않습니다.
Intel 원본 데이터는 이 폴더와 Git에 넣지 않습니다.
