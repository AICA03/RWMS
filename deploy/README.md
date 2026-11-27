# 서버 배포 (AWS EC2 한 대)

서버 한 대에 Docker 로 DB(pgvector) · 앱(FastAPI + React + 모델) · HTTPS 프록시(Caddy)를 띄운다.
구성은 [docker-compose.yml](docker-compose.yml), 이미지는 저장소 루트 [Dockerfile](../Dockerfile).

**데이터 경계 (BR-01 · BR-04)**

- 이미지와 깃에는 사진도 비밀도 없다. 현장 사진·바운딩 박스 가중치는 서버의 `${RWMS_DATA}` 아래에만 둔다.
- Intel 원본 데이터는 서버에 올리지 않는다 (시연은 현장 사진만 쓴다 — 11-11 결정).
- 키·비밀번호는 서버의 `deploy/.env` 에만 둔다. 문서·노션·채팅에 적지 않는다.
- 사진 주소(`/api/samples/…/images/…`)는 로그인한 사람만 받는다. 공개 URL 이 아니다.

## 지금 떠 있는 서버 (11-11 생성)

| 항목 | 값 |
|---|---|
| 주소 | <https://demo.example.com/> (HTTP 는 HTTPS 로 넘어간다) |
| AWS | 계정 `aws-account-example` · 서울(ap-northeast-2) · 인스턴스 `rwms-demo` `i-0example0000000000` (평소 t3.large, 사람이 몰리는 날만 c7i.2xlarge — 8절 · gp3 40GB) |
| 고정 IP | `203.0.113.10` (탄력적 IP, 태그 `rwms-demo`) |
| 방화벽 | 보안 그룹 `rwms-web` `sg-0example0000000000` — 80·443 전체. 22 는 원래 등록한 IP 만이었으나 **11-13 부터 모든 IP 에 열려 있다**(작업 장소가 자주 바뀌어서 — 발표 뒤 닫는다). 비밀번호 로그인은 꺼져 있어 등록된 키로만 들어온다 |
| SSH | 등록된 공개 키 2개 — `rwms-deploy`(김광수) · `rwms-daeho`(김대호, 11-18). 개인 키는 각자 PC `~/.ssh/rwms_ec2`. `ssh -i ~/.ssh/rwms_ec2 ubuntu@203.0.113.10` |
| 코드 | `~/FP` (깃 클론이 아니라 `git archive` 묶음 — 저장소가 비공개라 서버에 깃 인증을 두지 않았다). 올린 커밋은 `~/FP/REVISION`, 올린 기록은 `~/FP/DEPLOYS.log` |
| 설정 | `~/FP/deploy/.env` (권한 600). DB·시드 비밀번호는 서버에서 무작위 생성 — 문서·노션에 적지 않는다 |
| 데이터 | `/srv/rwms/{field,knowhow,weights,secrets}`. 현장 사진은 **부품 1,425개 · 7,125장**(11-12 적재 — v8c 매니페스트의 학습·검증 분할 중 5장이 다 있는 부품. 긴 변을 줄인 사본이다). 9~11차 수집분과 시험 분할은 없다 |

시드 계정 비밀번호 보기 (서버 SSH · bash): `grep ^SEED_PASSWORD= ~/FP/deploy/.env`

다른 사람이 SSH 하려면 그 사람이 만든 키의 **공개 키**(`.pub`) 한 줄을 서버 `~/.ssh/authorized_keys` 에 덧붙인다.
개인 키 파일을 주고받지 않는다. (22 번을 다시 등록한 IP 만으로 좁힌 뒤에는 그 PC 의 IP 도 보안 그룹에 더해야 한다.)

**새 코드 올리기** (내 PC · Git Bash, 저장소 루트) — 배포는 두 사람(김광수 · 김대호)이 한다. **push 를 먼저 하고 그 커밋을 올린다**
(서버가 돌리는 커밋을 깃에서 언제나 찾을 수 있게). 올리기 전에 `ssh … 'cat ~/FP/REVISION'` 이 내 커밋에 들어 있는지 본다:

```bash
git push origin feature/drive-inbox
REV=$(git rev-parse --short HEAD); WHO=이름; WHAT="무엇을 올리는지 한 줄"
git archive --format=tar.gz HEAD | ssh -i ~/.ssh/rwms_ec2 ubuntu@203.0.113.10 "tar -xzf - -C ~/FP && echo $REV > ~/FP/REVISION && echo \"\$(date -u +%FT%TZ) $REV $WHO $WHAT\" >> ~/FP/DEPLOYS.log && cd ~/FP/deploy && sudo docker compose up -d --build"
```

`deploy/Caddyfile` 을 고쳤으면 이어서 `sudo docker compose up -d --force-recreate caddy` (8절).

**비용을 멈추려면** AWS 콘솔 EC2 에서 `rwms-demo` 를 **중지**한다(종료가 아니다 — 종료하면 디스크가 지워진다).
다시 시작하면 주소는 그대로다.

## 1. 서버 준비

| 항목 | 값 |
|---|---|
| 인스턴스 | `t3.large` (2 vCPU · 8GB) 권장. 모델(CPU 추론)과 임베딩 모델(~1.1GB)이 같이 뜬다. 4GB 는 빠듯하다 |
| OS · 디스크 | Ubuntu 24.04 · gp3 40GB (이미지 ~4GB + 사진 + DB) |
| 주소 | 탄력적 IP 1개 (재시작해도 주소가 안 바뀌게) |
| 보안 그룹 | 22(SSH)는 **내 IP 만**, 80·443 은 전체 |

서버에 Docker 를 깐다 (서버 SSH · bash):

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # 다시 로그인해야 적용된다
```

## 2. 코드와 설정

서버 SSH · bash:

```bash
git clone https://github.com/AICA03/FP.git && cd FP/deploy
cp .env.example .env && nano .env        # 값 채우기 (아래 표)
sudo mkdir -p /srv/rwms/{field,knowhow,weights} && sudo chown -R "$USER" /srv/rwms
```

| `.env` | 넣을 값 |
|---|---|
| `POSTGRES_PASSWORD` | 새로 정한 DB 비밀번호 (영문·숫자) |
| `SITE_ADDRESS` | 탄력적 IP 가 `3.35.1.2` 면 `3-35-1-2.sslip.io` — 도메인을 사지 않아도 HTTPS 가 된다. 비우면 HTTP |
| `COOKIE_SECURE` | `SITE_ADDRESS` 를 채웠으면 `1`, 비웠으면 `0` |
| `SEED_PASSWORD` | 시드 계정 5명의 비밀번호 |
| `OPENAI_API_KEY` | 음성 메모·번역·보고서 글에 쓴다. 없어도 서비스는 뜬다 |
| `DEMO_MODE` | 시연 서버는 `1` (판정 생성·스트림은 이 값이 1 인 서버의 관리자만) |

> HTTP 로만 띄우면 로그인 비밀번호가 평문으로 지나간다. 인터넷에 여는 서버는 `SITE_ADDRESS` 를 채워 HTTPS 로 쓴다.

## 3. 띄우기

서버 SSH · bash, `FP/deploy` 에서:

```bash
docker compose up -d --build                                   # 첫 빌드는 10분쯤 걸린다
docker compose exec -w /app/backend app python scripts/seed.py  # 스키마 + 공정 RH·LH + 계정 5명 (새 DB 한 번만)
docker compose logs -f app                                     # 확인. Ctrl+C 로 빠져나온다
```

첫 실행 때 한 번, 검색용 임베딩 모델(~1.1GB)을 미리 받아 둔다. 안 하면 현장 지식을 처음 저장하는 요청이 1분 넘게 걸린다
(받은 모델은 `hf_cache` 볼륨에 남아 재시작해도 다시 받지 않는다):

```bash
docker compose exec app python -c "import sys; sys.path.insert(0, 'backend'); from app.services import embeddings; print(len(embeddings.embed_query('준비')))"
```

브라우저에서 `https://<SITE_ADDRESS>/` (또는 `http://<IP>/`)로 접속해 시드 계정으로 로그인한다.

## 4. 사진·가중치 올리기

내 PC 에서 서버로 복사한다 (내 PC · Git Bash). 현장 사진 묶음은 `ml/field_dataset` 의 dataset_vN 구성 그대로다.

```bash
scp -r <dataset_vN 폴더>/* ubuntu@<IP>:/srv/rwms/field/
scp <바운딩 박스 가중치>.pt ubuntu@<IP>:/srv/rwms/weights/
```

서버에서 적재한다 (서버 SSH · bash, `FP/deploy`):

```bash
docker compose exec -w /app/backend app python scripts/load_field.py --root /data/field
docker compose exec -w /app/backend app python scripts/embed_knowhow.py   # 현장 지식 임베딩 (글이 있을 때)
```

바운딩 박스 가중치를 쓰려면 `.env` 에 `BBOX_WEIGHTS=/data/weights/<파일>.pt` 를 적고 `docker compose up -d` 로 다시 띄운다.

## 5. Drive 수신함 켜기 (휴대폰 사진 → 판정)

휴대폰으로 찍어 Google Drive 에 올린 사진을 서버가 20초마다 가져와 판정한다. 규칙은 `backend/README.md` 「Drive 수신함」.
필요한 것은 셋이다 — **수신 폴더 · 서비스 계정 키 · 설정 한 줄**. 모델 가중치(분류·비드 박스)는 이미지에 들어 있다.

**① Drive 폴더** — 수신 폴더는 팀 폴더 `Final_Project_AICA / WeldingData` 다. 그 안에 `RH` · `LH` 폴더가 있어야 한다.
폴더 주소 `https://drive.google.com/drive/folders/<폴더 ID>` 의 ID 가 설정값이다.

**② 서비스 계정** — 서버가 사람 대신 Drive 를 읽는 계정이다 (Google Cloud 콘솔, 무료).

1. <https://console.cloud.google.com/> 에서 프로젝트를 만든다.
2. 「API 및 서비스 → 라이브러리」에서 **Google Drive API** 를 「사용」으로 켠다.
3. 「IAM 및 관리자 → 서비스 계정 → 서비스 계정 만들기」. 역할은 주지 않아도 된다.
4. 만든 계정의 「키 → 키 추가 → 새 키 만들기 → JSON」으로 키 파일을 내려받는다.
   (11-12 실제 등록은 다른 길로 했다 — 서버에서 키 쌍을 만들고 공개 인증서만 「기존 키 업로드」에 붙였다. 비밀 키가 PC 를 거치지 않는다. `HANDOFF_KKS.md`)
5. Drive 에서 `WeldingData` 폴더를 그 계정의 이메일(`…@….iam.gserviceaccount.com`)에 **뷰어**로 공유한다.

키 파일은 비밀번호와 같다. 깃·노션·채팅에 올리지 않는다 (BR-04). 서버로만 옮긴다 (내 PC · Git Bash):

```bash
scp -i ~/.ssh/rwms_ec2 <내려받은 키>.json ubuntu@203.0.113.10:/srv/rwms/secrets/drive-sa.json
```

**③ 설정** — 서버 `~/FP/deploy/.env` 의 `DRIVE_INBOX_FOLDER_ID=` 에 폴더 ID 를 채우고 다시 띄운다 (서버 SSH · bash, `FP/deploy`):

```bash
nano .env
sudo docker compose up -d
```

**확인** — 관리자로 로그인한 브라우저에서 `https://<주소>/api/drive-inbox` 를 연다. `enabled: true` · `running: true` 면 돌고 있다.
꺼져 있으면 `disabled_reason` 에 빠진 것이 나온다. 올린 사진이 판정으로 갔는지·왜 보류됐는지는 `recent` 에 있다.

**찍는 법** — 부품 하나의 비드 5개를 **비드마다 1장씩, 1번부터 순서대로 5장** 찍는다. 그 5장을 한 번에 골라 그 부품 쪽
(`RH`/`LH`) 폴더에 올린다. 올리고 30초쯤 조용하면 서버가 묶어 판정한다. 5장이 안 되거나 비드가 없는 사진(태그 메모 등)이
끼면 그 묶음은 판정하지 않고 보류한다. **한 장을 빼먹으면 그 뒤 부품들이 한 칸씩 밀리니** 부품 단위로 올린다.

## 6. 시연용으로 화면 채우기

빈 서버는 판정 이력·현장 지식·보고서가 없어 화면이 비어 있다. 아래 두 줄이 채운다 (서버 SSH · bash, `FP/deploy`):

```bash
sudo docker compose exec -w /app/backend app python scripts/load_field.py --root /data/field --split val --allow-resized --grouped-only
sudo docker compose exec -w /app/backend app python scripts/load_field.py --root /data/field --split train --append --allow-resized --grouped-only
sudo docker compose exec -w /app/backend app python scripts/make_demo_site.py --days 14 --per-day 92
```

지금 서버(11-12)는 이렇게 채워져 있다 — v8c 매니페스트 train·val 의 5장 부품 1,425개 · 판정 1,485건. **test 분할 사진은 서버에 올리지 않는다.**
부품을 나중에 더 넣었으면 `load_field.py … --append` 뒤 `make_demo_site.py --add --days 14` — 이력을 지우지 않고 판정이 없는 샘플만 더한다.

- 앞의 두 줄은 `/srv/rwms/field/{val,train}/` 의 현장 사진 묶음을 샘플로 넣는다(`--grouped-only` = 5장이 다 있는 부품만, `--append` = 지우지 않고 더함). `--allow-resized` 는 긴 변을 줄인 사본도 받는다는 뜻이다 —
  원본 해상도 묶음이 있으면 빼고 돌린다.
- 마지막 줄은 그 샘플을 **실제 모델로 판정**해 최근 14일에 흩어 놓고(`--per-day` = 하루 판정 수), 지난 날의 결함에 조치 기록을 붙이고, 현장 지식 8건과
  보고서 6종을 만든다. 판정은 모델 결과지만 **시각·조치·글은 예시**다. 성능 근거로 쓰지 않는다.
- 지울 때는 `… python scripts/make_demo_site.py --clear`. Drive 로 들어온 판정과 계정은 건드리지 않는다.
- 날짜는 돌린 날 기준이다. 며칠 뒤 다시 시연하면 `--clear` 뒤 다시 돌려 날짜를 맞춘다.

## 7. 고쳐 올리기 · 백업

```bash
git pull && docker compose up -d --build                               # 새 코드 반영
docker compose exec db pg_dump -U fp fp | gzip > ~/fp_$(date +%m%d).sql.gz   # DB 백업
docker compose down                                                    # 내리기 (데이터는 볼륨에 남는다)
```

스키마가 바뀐 릴리스는 `backend/README.md` 의 「따라잡기」 절을 본다 — 이 프로젝트는 마이그레이션 도구가 없다.

**매일 백업 (11-23)**: 그전에는 작업 전에 손으로 뜬 백업뿐이었다. `deploy/backup_db.sh` 가 `~/backup/daily_<UTC 날짜>.dump`
(`pg_dump -Fc`)를 남기고 14일 넘은 `daily_` 파일만 지운다(손으로 뜬 백업은 그대로). 서버에는 `ubuntu` 계정 cron 으로 걸려 있다 —
매일 03:10(한국 시간), 기록은 `~/backup/daily.log`. 서버를 새로 만들면 다시 건다:

```bash
( crontab -l 2>/dev/null | grep -v backup_db.sh; echo "10 18 * * * bash $HOME/FP/deploy/backup_db.sh >> $HOME/backup/daily.log 2>&1" ) | crontab -
```

되살릴 때는 `sudo docker compose exec -T db sh -c 'pg_restore --clean -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < ~/backup/daily_<날짜>.dump`.
백업은 서버 디스크 안에만 있다 — 서버(디스크)가 통째로 없어지는 경우는 막지 못한다.

## 8. 앱 둘로 나누기 · 서버 크기 (11-17)

앱은 같은 이미지로 둘이 뜬다. 조회가 몰릴 때 CPU 를 코어 수만큼 쓰게 하려는 것이다 — 프로세스 하나는 CPU 1개밖에 못 쓴다.

| 서비스 | 프로세스 | 받는 요청 |
|---|---|---|
| `app` | 1개 | 바꾸는 요청(POST·PUT·PATCH·DELETE) 전부 · 시연 스트림 · Drive 수신함 · 현장 지식 · 비슷한 사례 |
| `api` | CPU 수 − 2 (최소 2) | 나머지 조회(GET)와 화면 파일 |

- **왜 나눴나**: Drive 수신함·시연 스트림은 프로세스 안에 상태가 있어 여러 개 뜨면 같은 사진을 두 번 판정하고, 분류·임베딩 모델(1.1GB)은
  프로세스마다 따로 올라간다. 그래서 이것들은 `app` 한 곳에만 두고, 상태가 없는 조회만 `api` 로 보낸다. 나누는 규칙은 `Caddyfile` 에 있다.
- **새 조회 API 를 만들 때**: 프로세스 안의 상태(전역 변수·러너)나 모델을 쓰면 `Caddyfile` 의 `@stateful` 에 경로를 더한다. DB 만 읽으면 그대로 둔다.
- **프로세스 수**는 서버를 키우면 따라 늘어난다(`t3.large` 2개 · `c7i.2xlarge` 6개). 직접 정하려면 `.env` 에 `API_WORKERS=4`.
- **DB 연결**: `app` 은 프로세스당 90, `api` 는 30(`DB_POOL_MAX`). PostgreSQL 한도는 300 — `api` 를 7개 넘게 띄우려면 한도를 같이 올린다.
- `Caddyfile` 을 고친 뒤에는 `docker compose up -d --force-recreate caddy` — 파일 하나를 붙인 것이라 그냥 `up` 으로는 새 내용을 못 읽는다.

**읽기 전용 링크로 들어온 사람이 5초마다 화면을 새로 받는 상황**(2초에 걸쳐 도착 · 40초 · 오류는 전부 0건, 칸은 새 판정 확인 요청의 중앙값 / 느린 5%):

| 서버 | 50명 | 100명 | 200명 |
|---|---|---|---|
| `t3.large` (2 vCPU · `api` 2개) | 0.19초 / 1.0초 | 0.87초 / 3.5초 | 5초대 (서버 안에서 잰 값) |
| `c7i.2xlarge` (8 vCPU · `api` 6개) | — | 0.29초 / 1.3초 | 0.33초 / 1.0초 |
| `c7i.2xlarge` · 나누기 전(프로세스 1개) | — | 0.24초 / 1.5초 | 1.2초 / 4.3초 |

- **평소는 `t3.large`, 사람이 몰리는 날(발표)만 `c7i.2xlarge`** 로 키운다. 인스턴스를 멈추고 종류만 바꿔 다시 켜면 된다(3분쯤 끊김, 탄력적 IP 라 주소는 그대로, 설정은 손댈 것 없음).
- 사번 로그인이 한꺼번에 몰리면 따로 느리다 — 비밀번호 대조(bcrypt)가 한 건에 CPU 0.3초다. 읽기 전용 링크는 이것을 안 거친다.
- 재시작 직후 첫 「비슷한 사례」 조회는 임베딩 모델을 읽느라 20초쯤 걸린다. 발표 전에 한 번 눌러 둔다.

## 9. 비용 (서울 리전 어림)

| 항목 | 월 |
|---|---|
| `t3.large` 상시 | 약 11만 원 |
| `c7i.2xlarge` (발표 기간만) | 하루 약 1만 4천 원 |
| gp3 40GB + 탄력적 IP | 약 1만 원 |

시연 기간에만 켜 두고 안 쓸 때는 인스턴스를 **중지**하면 디스크 값만 나간다. 탄력적 IP 는 인스턴스가 꺼져 있어도 과금된다.
