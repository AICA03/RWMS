# backend — DB 계층

[데이터베이스_설계서.md](../데이터베이스_설계서.md) v1.3(테이블 11개)을 코드로
옮긴 것이다. **스키마의 진실은 `app/db/models.py`** 이고, 문서와 다르면 코드가
기준이다. 대신 컬럼을 바꾸면 설계서도 같이 고친다 (BR-05, BR-14).

아직 API는 없다. DB 스키마·시드·적재까지다.

## 구성

| 파일 | 내용 |
|---|---|
| `docker-compose.yml` | PostgreSQL 16 + pgvector |
| `app/db/models.py` | 테이블 11개 |
| `app/db/session.py` | 연결과 스키마 생성 |
| `app/db/access.py` | **접근 제어.** 모든 판정 조회가 여기를 거친다 |
| `scripts/seed.py` | 공정 6 + 사용자 5 |
| `scripts/load_intel.py` | `manifest.csv` → `weld_sample` 4,040행 |

## 실행

```bash
cd backend
pip install -r requirements.txt
docker compose up -d
python scripts/seed.py
python scripts/load_intel.py --root "$WELD_DATA_ROOT"
```

접속 정보는 `docker-compose.yml`의 기본값(`fp:fp@localhost:5432/fp`)을 쓴다.
바꾸려면 `.env`에 `DATABASE_URL`을 넣는다.

### 시드 비밀번호

**코드에 비밀번호를 넣지 않는다** (BR-04). `SEED_PASSWORD`가 없으면 무작위로
만들어 화면에 한 번만 찍는다. 고정하려면:

```bash
SEED_PASSWORD=... python scripts/seed.py
```

### 분할 파일

`manifest.csv`의 원본 `SPLIT`은 비지도용이라 지도학습에 부적합하다. 배치 단위
분할 파일이 있으면 넘긴다 (BR-02).

```bash
python scripts/load_intel.py --split-file ../ml/splits/v2_661717_s42.json
```

안 넘기면 원본 `SPLIT`이 들어가고 경고가 뜬다.

## 마이그레이션을 쓰지 않는다

시연 전까지 지켜야 할 운영 데이터가 없다. 스키마를 바꾸면 다시 만들고 시드를
재적재한다.

```bash
python scripts/seed.py --reset
```

운영 데이터가 생기는 시점에 다시 판단한다 (설계서 7장).

## 접근 제어 — 구현할 때 반드시 읽을 것

FR-22·NFR-13이 **필수(M)** 이고 수용 기준이 "화면과 **데이터 요청 모두**에서
담당 외 작업의 무단 조회·변경 차단"이다.

**엔드포인트마다 손으로 조건을 붙이지 않는다.** 반드시 한 군데를 빠뜨리고,
빠뜨린 곳은 조용히 열려 있는다. `app/db/access.py`의 함수를 거친다.

```python
from app.db.access import Principal, scope_inspections, require_process

stmt = select(Inspection).where(Inspection.inspection_id == target)
stmt = scope_inspections(stmt, who)      # 조회
require_process(who, process_id)         # 쓰기 직전
```

`Principal`은 **로그인 시점에 확정**해 세션에 싣는다. 근무 중에 관리자가 담당을
바꿔도 그 세션에는 반영되지 않는다. 재로그인해야 한다 (설계서 3.10).

`scope_inspections`(공정 범위)와 `scope_statistics`(라인 범위)는 **다르다.**
라인 통계를 볼 수 있다고 그 라인의 모든 공정 상세를 열 수 있는 것이 아니다.

## 알려진 문제

**Docker Desktop이 안 뜨면** — `%LOCALAPPDATA%\Docker\run\`에 죽은 소켓 파일이
남아 "The file cannot be accessed by the system" 오류가 난다. 어떤 방법으로도
지워지지 않고 **재부팅해야 풀린다.** `wsl --shutdown`만으로는 안 된다.
