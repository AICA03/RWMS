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
| AWS | 계정 `aws-account-example` · 서울(ap-northeast-2) · 인스턴스 `rwms-demo` `i-0example0000000000` (t3.large · gp3 40GB) |
| 고정 IP | `203.0.113.10` (탄력적 IP, 태그 `rwms-demo`) |
| 방화벽 | 보안 그룹 `rwms-web` `sg-0example0000000000` — 22 는 광수 PC IP 만, 80·443 전체 |
| SSH | 키 페어 `rwms-deploy` (개인 키는 광수 PC `~/.ssh/rwms_ec2`). `ssh -i ~/.ssh/rwms_ec2 ubuntu@203.0.113.10` |
| 코드 | `~/FP` (깃 클론이 아니라 `git archive` 묶음 — 저장소가 비공개라 서버에 깃 인증을 두지 않았다). 올린 커밋은 `~/FP/REVISION` |
| 설정 | `~/FP/deploy/.env` (권한 600). DB·시드 비밀번호는 서버에서 무작위 생성 — 문서·노션에 적지 않는다 |
| 데이터 | `/srv/rwms/{field,knowhow,weights}`. **현장 사진은 아직 없다** — 원본 해상도 묶음(dataset_vN)이 필요하다 (광수 PC 의 `ds_v5/crop` 은 줄인 사본이라 `load_field.py` 가 거부) |

시드 계정 비밀번호 보기 (서버 SSH · bash): `grep ^SEED_PASSWORD= ~/FP/deploy/.env`

다른 PC 에서 SSH 하려면 보안 그룹 `rwms-web` 의 22 번 규칙에 그 PC 의 IP 를 더하고, 그 PC 의 공개 키를 서버
`~/.ssh/authorized_keys` 에 넣는다. 개인 키 파일을 주고받지 않는다.

**새 코드 올리기** (광수 PC · Git Bash, 저장소 루트):

```bash
git archive --format=tar.gz HEAD | ssh -i ~/.ssh/rwms_ec2 ubuntu@203.0.113.10 "tar -xzf - -C ~/FP && cd ~/FP/deploy && sudo docker compose up -d --build"
```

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

## 5. 고쳐 올리기 · 백업

```bash
git pull && docker compose up -d --build                               # 새 코드 반영
docker compose exec db pg_dump -U fp fp | gzip > ~/fp_$(date +%m%d).sql.gz   # DB 백업
docker compose down                                                    # 내리기 (데이터는 볼륨에 남는다)
```

스키마가 바뀐 릴리스는 `backend/README.md` 의 「따라잡기」 절을 본다 — 이 프로젝트는 마이그레이션 도구가 없다.

## 6. 비용 (서울 리전 어림)

| 항목 | 월 |
|---|---|
| `t3.large` 상시 | 약 11만 원 |
| gp3 40GB + 탄력적 IP | 약 1만 원 |

시연 기간에만 켜 두고 안 쓸 때는 인스턴스를 **중지**하면 디스크 값만 나간다. 탄력적 IP 는 인스턴스가 꺼져 있어도 과금된다.
