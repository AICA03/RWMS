# 서버 배포 (AWS EC2 한 대)

서버 한 대에 Docker 로 DB(pgvector) · 앱(FastAPI + React + 모델) · HTTPS 프록시(Caddy)를 띄운다.
구성은 [docker-compose.yml](docker-compose.yml), 이미지는 저장소 루트 [Dockerfile](../Dockerfile).

**데이터 경계 (BR-01 · BR-04)**

- 이미지와 깃에는 사진도 비밀도 없다. 현장 사진·바운딩 박스 가중치는 서버의 `${RWMS_DATA}` 아래에만 둔다.
- Intel 원본 데이터는 서버에 올리지 않는다 (시연은 현장 사진만 쓴다 — 11-11 결정).
- 키·비밀번호는 서버의 `deploy/.env` 에만 둔다. 문서·노션·채팅에 적지 않는다.
- 사진 주소(`/api/samples/…/images/…`)는 로그인한 사람만 받는다. 공개 URL 이 아니다.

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
