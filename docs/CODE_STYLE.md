# CODE_STYLE — 코드 작성 규칙

_실증-03 · v1.0 · 2026-09-22 · 작성 김광수_
_`CONVENTION.md` 3.1의 상세판. 그쪽이 "무엇을"이면 여기는 "어떻게, 왜"다._

---

## 0. 왜 이 문서가 필요한가 — 실측

`CONVENTION.md`는 09-18부터 "`ruff format`을 커밋 전에 실행한다"고 적어 두었다.
**지켜지지 않았다.** 이유는 규칙이 나빠서가 아니라 **설정 파일이 없어서**다.

2026-09-22에 저장소의 파이썬을 사람별로 재어 봤다.

| 코드 | 파일 | 줄 | 최장 줄 | 100자 초과 | `os.path` | `Path(` | f-string | `%` 포맷 | 타입 힌트 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `backend/` (김광수) | 7 | 1,344 | 90 | 0 | 0 | 5 | 38 | 0 | 18/18 |
| `work/` (김광수) | 60 | 7,749 | 115 | 14 | **609** | 2 | 284 | **136** | 0/170 |
| `ml/src` `ml/scripts` (김대호) | 25 | 4,728 | **149** | **145** | 8 | 57 | 35 | 다수 | 121/136 |
| `ml/stage3/src` (김대호) | 12 | 1,994 | 119 | 15 | 0 | 36 | 166 | 17 | 50/50 |
| `cls_head/` (신성우) | 19 | 3,172 | 100 | 0 | 0 | 11 | 125 | 0 | 54/160 |

**같은 팀 안에서 정반대다.** 경로는 한 사람은 `os.path` 609번, 다른 사람은 `Path`
57번. 문자열은 한쪽은 `%` 136번, 다른 쪽은 f-string만. 한 파일에 149자 줄이 있고
다른 폴더는 90자를 안 넘긴다.

그리고 **`ruff`가 읽는 설정 파일이 저장소 어디에도 없었다.** 지금 `ruff format
--check`를 돌리면 **120개 중 77개가 바뀐다.** 각자 설치한 ruff의 기본값이 규칙
노릇을 하고 있었고, 버전이 다르면 기본값도 다르다. 두 사람이 같은 파일을
포맷하면 서로 되돌리는 커밋이 생긴다.

**그래서 이 문서는 규칙을 늘리는 것이 아니라 도구에 넘긴다.** 사람이 기억해야
하는 규칙은 도구가 못 잡는 것만 남긴다 (4장).

---

## 1. 도구가 정한다 — 파이썬

설정은 `pyproject.toml` 한 파일이다. **규칙을 바꾸려면 그 파일을 바꾸고, 문서는
그 다음이다.**

### 1-1. 커밋 전에 돌리는 것

```bash
ruff format . && ruff check . --fix
```

**커밋하는 파일은** 둘 다 깨끗해야 한다. 둘째 명령이 고치지 못한 것이 남으면 손으로
고친다. 커밋하지 않는 개인 스크립트(미추적 `work/*.py`)는 자기 몫이다.
**`# noqa`로 덮지 않는다** — 정말 예외라면 이유를 옆에 적는다.

```python
from det_pr_map import ROOT, iou  # noqa: E402  sys.path 를 먼저 손봐야 해서
```

### 1-2. 고정한 값과 이유

| 항목 | 값 | 왜 |
|---|---|---|
| 줄 길이 | **100** | 88은 김대호 님 코드 8,264줄을 다시 감고, 120은 5,643줄이다. 100은 6,599줄로 중간이면서 두 파일을 나란히 놓고 볼 수 있는 폭이다. **팀에서 이견이 있으면 이 숫자 하나만 바꾸면 된다** |
| 대상 파이썬 | **3.8** | **파드가 3.8.10이다.** 로컬이 3.12여도 이 값을 올리면 `list[Path]` 같은 3.9+ 문법이 서버에서 import 시점에 `TypeError`를 낸다. 구문 검사는 통과해서 겉으로 멀쩡해 보인다 — 실제로 겪었다 (`ml/stage3/README.md`) |
| 따옴표 | 큰따옴표 | 세 사람 코드 전부 이미 그렇다 |
| import 정렬 | isort (`I`) | 지금 201줄이 어긋나 있다. 도구가 맞추면 사람이 신경 쓸 일이 없다 |
| 줄 길이 경고 `E501` | **끈다** | 포매터가 코드는 다 감아 준다. 못 감는 것은 긴 문자열·URL·한글 docstring인데, 그걸 경고로 잡으면 노이즈가 되어 아무도 안 본다 |
| 노트북 | 제외 | Colab 셀 매직(`!pip`, `%cd`)이 문법 오류로 잡힌다. 노트북은 실험 기록이지 코드베이스가 아니다 |
| `out/` `data/` `model/` | 제외 | 산출물이다 |

### 1-3. `from __future__ import annotations` — 모든 모듈 첫 import

```python
"""모듈 설명."""

from __future__ import annotations

import csv
```

위 대상 파이썬(3.8)과 같은 이유다. 이게 있어야 `def f(x: list[int]) -> dict | None`
같은 표기를 3.8에서도 쓸 수 있다. `FA` 규칙이 빠진 파일을 잡아 준다.

### 1-4. 일회성 스크립트의 `sys.path` — 허용하되 한 가지 형태로

`work/`·`ml/scripts/`·`backend/scripts/`는 패키지로 설치하지 않으므로 옆 파일을
import하려면 `sys.path`를 손봐야 한다. 지금 세 가지 형태가 있다. 하나로 한다.

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.models import Inspection  # noqa: E402
```

`os.path.dirname(os.path.abspath(__file__))`보다 짧고, `parents[1]`로 몇 단계
위인지가 보인다. 이 폴더들은 `pyproject.toml`에서 `E402`를 끄니 `noqa`도 필요 없다.

---

## 2. 도구가 정한다 — 프론트엔드

소민 님이 09-17에 잡아 둔 설정이 이미 완전하다. **바꾸지 않고 그대로 규칙으로 올린다.**

| 항목 | 설정 | 파일 |
|---|---|---|
| 포매터 | Prettier — 세미콜론 없음 · 작은따옴표 · 끝 쉼표 | `frontend/.prettierrc.json` |
| 린터 | oxlint — `react/rules-of-hooks` 오류, `only-export-components` 경고 | `frontend/.oxlintrc.json` |
| 타입 검사 | `tsc -b` | `frontend/tsconfig.json` |
| 들여쓰기 | 2칸 · LF | `frontend/.editorconfig` |

### 2-1. 커밋 전에 돌리는 것

```bash
cd frontend && npm run format && npm run lint && npm run typecheck
```

### 2-2. 지금 코드에서 뽑은 규칙

| 규칙 | 근거 |
|---|---|
| 화면은 `src/pages/`에 파일 하나 = 화면 하나. `PascalCase` 파일명, `export default function` | `DashboardPage.tsx` 등 4개 전부 |
| 스타일은 CSS 모듈. 컴포넌트 옆에 `이름.module.css`, 색·간격은 `src/index.css`의 `var(--…)` | `frontend/README.md` |
| 타입만 가져올 때는 `import { type FormEvent }` | `LoginPage.tsx` |
| 목 데이터는 `src/mocks/`에만. 계약이 정해지면 **타입은 유지하고 출처만** API로 | `records.ts` 머리 주석 |
| 상수는 `UPPER_SNAKE` (`MENU`, `RECORDS`, `CUT`) | `AppLayout.tsx` · `records.ts` |
| `any`를 쓰지 않는다. 형태를 모르면 `unknown`으로 받고 좁힌다 | — |

---

## 3. 세 사람 코드에서 이미 같은 것 — 그대로 규칙으로

측정해 보니 **다른 것보다 같은 것이 더 많았다.** 이건 정하지 않아도 지켜지고 있으니
문서에 박아만 둔다.

| 이미 하고 있는 것 | 예 |
|---|---|
| **모듈 첫 줄에 docstring — 무엇을 왜 하는지, 스크립트면 사용법 한 줄** | 세 사람 60여 파일 전부 |
| **주석은 한국어. 무엇이 아니라 왜** | `# ultralytics 분류기는 eval 모드에서 이미 softmax 를 건 확률을 낸다. 무조건 한 번 더 걸면 분포가 평평해져…` |
| 매직 넘버는 상수로 올리고 **출처를 옆에** | `EXPECTED_MISSING = 3  # 원본에 이미지 없는 샘플이 정확히 3개 (데이터 분석서 실측)` |
| 요구사항·설계서 번호를 코드에 인용 | `# FR-06 수용 기준의 "재검사 상태(…)"` · `(설계서 3.4)` · `BR-02` |
| `open(..., encoding="utf-8")` — 항상 | 예외 없음 |
| 클래스 `PascalCase` · 함수·변수 `snake_case` · 상수 `UPPER_SNAKE` | 예외 없음 |

---

## 4. 도구가 못 잡는다 — 사람이 지킬 것

여기만 외우면 된다. 나머지는 1·2장의 명령이 잡는다.

### 4-1. 조용히 실패하지 않는다

```python
# 나쁨 — 파일이 없으면 아무 일도 없었던 것처럼 넘어간다
try:
    data = json.load(open(path))
except Exception:
    data = {}

# 좋음 — 무엇이 없는지, 어떻게 해야 하는지
if not path.is_file():
    sys.exit(f"분할 파일이 없다: {path}\n  ml/splits/ 에서 복사한다")
```

**이 프로젝트에서 실제로 당한 일이다.** `load_intel.py`가 분할 파일에서 목록을 못
찾자 **조용히 원본 SPLIT으로 넘어갔고**, 배치 216개가 학습·검증·시험에 걸친 채로
적재됐다. 그 상태로 학습하면 성능이 부풀려진다 (BR-02). 지금 코드는 못 찾으면
중단한다.

`try: … except Exception: pass`는 **`sys.stdout.reconfigure` 한 곳만 허용**한다
(4-4). 그 외는 잡을 예외를 이름으로 적고, 잡은 뒤에 무엇을 하는지 적는다.

### 4-2. 개인 경로를 코드에 넣지 않는다

```python
# 나쁨 — 다른 사람 컴퓨터에서 안 돈다. 김광수의 work/ 스크립트가 이렇게 돼 있다
ROOT = os.environ.get("WELD_ROOT", r"C:\Users\김광수\Desktop\자료\Final_project")

# 좋음 — 저장소 기준 상대 위치
ROOT = Path(__file__).resolve().parents[1]

# 데이터는 환경변수. 이름은 .env.example 에 있는 것만 쓴다
DATA = Path(os.environ["WELD_DATA_ROOT"])
```

환경변수를 새로 만들면 `.env.example`에 이름과 형식을 같이 적는다 (`CONVENTION.md` 3.3).

### 4-3. 새 코드는 `pathlib`, 있는 코드는 건드리지 않는다

`work/`의 `os.path` 609번을 고치려고 커밋하지 않는다. **동작이 안 바뀌는 수정은
diff만 늘린다.** 새로 쓰는 파일과 어차피 고치는 함수만 `Path`로 한다.

같은 이유로 **`%` 포맷도 있는 것은 두고, 새 코드는 f-string**이다.
(`ruff --fix`의 `UP031`이 `%`를 f-string으로 바꿔 주지만, 남의 파일에서는 돌리지
않는다 — 6장.)

### 4-4. Windows 콘솔 — 스크립트 첫머리 한 덩어리로

한글을 `print`하면 cp949 콘솔에서 죽는다. 세 사람이 각자 다른 모양으로 막고 있다.
**이 형태 하나로 한다.**

```python
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001  stdout 이 바뀐 환경(pytest·IDE)에서는 없는 메서드일 수 있다
    pass
```

`try` 없이 쓰면 pytest 캡처나 일부 IDE에서 `AttributeError`가 난다. 서비스 코드
(`backend/app/`)에는 넣지 않는다 — 콘솔에 찍지 않으니 필요 없다.

### 4-5. 타입 힌트 — 어디까지

| 위치 | 요구 |
|---|---|
| `backend/app/` · `ml/src/` · `cls_head/` | **공개 함수·메서드 전부.** 다른 파일이 부르는 것이다 |
| `work/` · `ml/scripts/` | 없어도 된다. 한 번 돌리고 버리는 것이다 |
| 테스트 | 없어도 된다 |

지금 `work/`는 0/170이고 `backend/`는 18/18이다. **둘 다 맞다.** 용도가 다르다.

### 4-6. `print`와 `logging`

| 위치 | 쓰는 것 |
|---|---|
| 스크립트 (`work/` `ml/scripts/` `backend/scripts/`) | `print`. 지금 전부 그렇다. 바꾸지 않는다 |
| 서비스 (`backend/app/`, 앞으로의 FastAPI) | `logging`. 요청 ID·시각이 붙어야 나중에 찾는다 |

지금 저장소에 `logging`이 0번이다. **서비스 코드가 생길 때 그때 시작한다.** 미리
규칙만 두면 아무도 안 지킨다.

### 4-7. 이름 — 짧은 변수는 짧은 범위에서만

```python
for k in range(n_folds):          # 좋음 — 세 줄짜리 루프
    ...

pc = r.boxes.conf.cpu().numpy()   # 나쁨 — 30줄 뒤에 pc 가 뭔지 다시 올라가서 본다
pred_conf = r.boxes.conf.cpu().numpy()
```

한 화면(약 30줄) 밖에서도 쓰이는 변수는 뜻이 보이는 이름으로 한다.

---

## 5. 테스트

| 항목 | 규칙 |
|---|---|
| 도구 | `pytest` |
| 위치 | 코드 옆 `tests/` — `ml/stage3/src/cls_head/tests/`처럼 |
| 파일명 | `test_*.py` |
| **함수명** | **한국어 허용.** `test_Good은_전부_0()`, `test_복합_카테고리는_두_자리가_1()` — 신성우 님 테스트 95개가 이 방식이고 **실패 메시지가 곧 설명이 된다.** 코드 식별자에는 한글을 쓰지 않지만 테스트 이름은 문서다 |
| 공용 픽스처 | `tests/conftest.py`. 테스트마다 손으로 복제하면 한쪽만 따라간다 (`cls_head/tests/conftest.py` 머리 주석) |
| 검증 스크립트 | `backend/scripts/smoke_test.py`처럼 **DB가 필요한 것**은 pytest 밖에 둔다. 끝나면 자기가 만든 것을 지운다 |

실행:

```bash
pytest -q
```

---

## 6. 적용 순서 — 남의 브랜치를 한꺼번에 포맷하지 않는다

**이게 제일 중요하다.** 지금 `ruff format .`을 루트에서 돌리면 6,599줄이 바뀐다.
그것을 한 사람이 커밋하면 **다른 세 브랜치가 전부 충돌한다.**

| 순서 | 누가 | 무엇 |
|---|---|---|
| 1 | 김광수 | `pyproject.toml` · `.editorconfig` · `.gitattributes`를 `integration`에 올린다. **코드는 손대지 않는다** |
| 2 | 각자 | 자기 브랜치를 `integration`에 맞춘다 (`git merge integration`) |
| 3 | **각자, 자기 폴더만** | `ruff format <내 폴더> && ruff check <내 폴더> --fix`. **로직 변경 없이 그것만** 한 커밋으로. 메시지는 `style: ruff 적용 (<폴더>)` |
| 4 | 김광수 | 3의 커밋 해시를 `.git-blame-ignore-revs`에 모은다. `git blame`이 포맷 커밋을 건너뛴다 |
| 5 | 이후 전원 | **고치는 파일만** 포맷한다. 옆 파일은 두더라도 안 건드린다 |

`.git-blame-ignore-revs`를 쓰려면 한 번만:

```bash
git config blame.ignoreRevsFile .git-blame-ignore-revs
```

### 폴더 담당

| 폴더 | 담당 | 3단계 시점 |
|---|---|---|
| `backend/` | 김광수 | 이 문서와 같은 커밋에서 완료 |
| `work/` | 김광수 | 위와 같음 |
| `ml/src` `ml/scripts` `ml/stage3` | 김대호 | 실험 큐가 안 돌 때 |
| `cls_head/` | 신성우 (원본) · 김대호 (적응본) | 원본은 신성우 님이 결정 |
| `frontend/` | 소민 | 이미 Prettier 적용됨. 할 일 없음 |

---

## 7. 이 문서가 정하지 않는 것

- **파일·브랜치·커밋 이름** — `CONVENTION.md` 1장 · BR-08
- **어느 폴더를 누가 고치나** — `CONVENTION.md` 3.2
- **실험 코드의 config 구조** (`ml/experiments/configs/`) — `ml/README.md`
- **API 응답 형태** — 미정 (`ARCHITECTURE.md`)

---

## 8. 개정

| 판 | 날짜 | 내용 |
|---|---|---|
| v1.0 | 2026-09-22 | 최초. 사람별 실측 표, `pyproject.toml` 신설, 줄끝·에디터 설정을 루트로 확장 |
