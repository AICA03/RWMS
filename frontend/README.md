# FP 프론트엔드

React + TypeScript + Vite 초기 개발 환경 (2026-09-17).
현재 화면은 공식 Vite 예제입니다. 업무 화면·로그인·라우팅·API 연동은 아직 구현하지 않았습니다.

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
이미 `.env`가 있다면 복사 명령은 생략합니다. 현재 예제는 백엔드와 환경변수 없이도 실행됩니다.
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
- `src/App.tsx`: 현재 기본 예제 화면
- `src/App.css`, `src/index.css`: 예제 스타일
- `src/assets/`, `public/`: 공식 템플릿 정적 파일
- `vite.config.ts`: 개발·빌드 설정

페이지·공통 컴포넌트·API 폴더는 실제 기능을 추가할 때 만듭니다.
스타일 라이브러리, 라우팅 방식 및 API 계약은 [확인 필요]이며 이 초기 세팅에서 정하지 않았습니다.

## 협업

- 패키지 관리 도구는 npm을 사용합니다.
- 내려받은 의존성 설치에는 `npm ci`를 사용합니다.
- 패키지를 추가할 때는 `npm install <패키지명>`을 사용하고 `package.json`과 `package-lock.json`을 함께 반영합니다.
- PR 전에 lint, format:check, build를 실행합니다.
- 작업 브랜치에서 개발하고 PR 대상은 `integration`으로 지정합니다. 최소 1인 리뷰 후 병합합니다.
- Python의 Ruff는 프론트엔드 검사에 사용하지 않습니다. 이 폴더는 Oxlint와 Prettier를 사용합니다.

## 환경변수와 데이터

`.env.example`에는 변수 이름과 빈 값 또는 공개 예시만 기록합니다.
`VITE_API_BASE_URL`은 향후 API 연동용 자리이며 현재 코드에서는 사용하지 않습니다.
`VITE_*` 값은 브라우저에 공개됩니다. API 키·비밀번호·비밀 토큰을 넣지 않습니다.
`.env*` 실제 설정, `node_modules/`, `dist/`는 커밋하지 않습니다.
Intel 원본 데이터는 이 폴더와 Git에 넣지 않습니다.
