# 실증-03 — 로봇 용접 품질 이상 탐지·대응 AI 시스템

대박조 파이널 프로젝트 · 광주인공지능사관학교 · KITECH 연계

멀티모달(이미지·오디오·센서)로 용접 이상을 탐지하고 결함 종류를 분류한 뒤,
원인 파라미터의 수정값을 반환하고, RAG 기반으로 품질 보고서와 인수인계 자료를
자동 작성한다.

---

## 작업 시작 전에 읽을 것

이 순서로 읽는다. **LLM 에이전트에게도 같은 순서를 지시한다.**

| 순서 | 문서 | 내용 |
|---|---|---|
| 1 | [CONVENTION.md](CONVENTION.md) | 커밋·브랜치·데이터·코드·실험 규칙 |
| 2 | [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) | 목적·범위·데이터·성공 기준 |
| 3 | [ARCHITECTURE.md](ARCHITECTURE.md) | 시스템 구조·Agent·채널 설계 |
| 4 | `HANDOFF_*.md` — [HANDOFF_KKS.md](HANDOFF_KKS.md) (DB·백엔드·문서) · [HANDOFF_SSW.md](HANDOFF_SSW.md) (분류기·오디오/센서) | 최근 진행 상황. 운영 방식은 [HANDOFF.md](HANDOFF.md) |

---

## 저장소

```bash
git clone https://github.com/AICA03/FP.git
```

기본 브랜치는 `integration`이다. 작업은 `feature/영역` 브랜치에서 하고 PR은
`integration`을 대상으로 한다. `main`에는 직접 push하지 않는다 (BR-06).

---

## 환경 설정

Python 3.10 이상.

```bash
python -m venv .venv && source .venv/bin/activate
```

Windows PowerShell에서는 `.venv\Scripts\Activate.ps1`을 쓴다.

```bash
pip install -r requirements.txt
```

환경변수 파일을 만든다. **`.env`는 절대 커밋하지 않는다.**

```bash
cp .env.example .env
```

---

## 데이터

Intel Robotic Welding Multimodal Dataset을 Hugging Face에서 승인받아 내려받는다.
영상(.avi)은 사용하지 않으므로 제외한다.

```
intel_weld_full/raid/intel_robotic_welding_dataset/
├── manifest.csv
└── <배치명>/<샘플ID>/
    ├── images/*.jpg
    ├── <샘플ID>.csv
    └── <샘플ID>.flac
```

**Intel Research Use License를 따른다.** 공개 저장소·공개 URL에 재배포하지 않고
상업적으로 쓰지 않는다. 접근이 통제된 비공개 연산 환경(대여 GPU 클러스터, 팀 전용
저장소)에 학습 목적으로 복제하는 것은 허용된다 (BR-01). `.gitignore`에 이미
등록되어 있다.

손상된 이미지를 먼저 걸러낸다.

```bash
python work/scan_images.py
```

---

## 실행

_애플리케이션은 아직 구현 전이다. 아래는 현재 돌릴 수 있는 실험 스크립트다._

이미지 분류 — 입력 해상도 비교.

```bash
python work/res_experiment.py --epochs 10 --per-sample 2 --workers 8
```

백본·종횡비 비교 (ResNet50 vs YOLO11x-cls).

```bash
python work/softmax_backbone.py --epochs 10 --workers 8
```

5개 각도 뷰 결합 평가.

```bash
python work/multiview.py --epochs 10 --workers 8
```

검출 학습곡선 + 입력 크기 비교.

```bash
python work/detect_curve.py --epochs 100
```

측정 결과는 [모델_실험_결과.md](모델_실험_결과.md)에 정리되어 있다.

---

## 테스트

커밋 전에 실행하고 결과를 HANDOFF에 적는다.

```bash
pytest -q
```

포매터와 린터를 함께 돌린다. 설정은 `pyproject.toml`, 규칙 설명은
[CODE_STYLE.md](CODE_STYLE.md).

```bash
ruff format . && ruff check . --fix
```

프론트엔드는 따로 돈다.

```bash
cd frontend && npm run format && npm run lint && npm run typecheck
```

**처음 적용할 때 남의 폴더를 포맷하지 않는다.** 자기 폴더만 한 커밋으로
(CODE_STYLE.md 6장).

---

## GPU 서버

GIST 슈퍼컴퓨팅센터 (KubeSphere) · Tesla V100-SXM2-32GB.
접속·실행·복구 절차는 [GPU서버_사용법.md](GPU서버_사용법.md)에 있다.
KubeSphere 콘솔 주소와 계정은 노션 "GPU 서버 사용법" 페이지에 있다 (BR-04).

파드가 재생성되면 컨테이너 환경이 초기화된다. **웹 터미널에서** 복구 스크립트를
실행한다.

```bash
bash /data/setup/init.sh
```

`/dev/shm` 크기를 확인한다. `8.0G`가 아니면 DataLoader가 죽는다.

```bash
df -h /dev/shm
```

`/data`는 PVC라 파드가 재시작해도 유지된다. 그 밖의 경로는 사라진다.

인터넷은 된다. 다만 `curl`이 설치되어 있지 않아 연결 확인이 실패로 보일 수 있다.
`wget`·Python·pip·apt는 정상 동작하므로 사전학습 가중치도 서버에서 바로 받는다.

접속·실행·복구 절차는 [GPU서버_사용법.md](GPU서버_사용법.md)에 있다.

---

## 자주 겪는 오류

**`ConnectionResetError` — DataLoader 워커가 죽는다**

`/dev/shm`이 64MB다. YAML에 `emptyDir medium:Memory` 볼륨을 추가해 8Gi로 늘린다.
임시 회피는 `--workers 0`.

**`Host key verification failed` — 파드 재생성 후 SSH 접속 실패**

호스트 키가 바뀌었다. 기존 항목을 지우고 다시 접속한다.

```bash
ssh-keygen -R "[203.0.113.30]:32302"
```

**`Permission denied (publickey)` — 키가 있는데도 거부된다**

파드가 초기화되어 `authorized_keys`가 사라졌다. 웹 터미널에서
`bash /data/setup/init.sh`를 실행한다.

**Git Bash에서 SSH가 키를 못 찾는다**

홈 경로의 한글이 CP949로 깨진다. ASCII 경로의 키 사본을 쓴다.

```bash
ssh -i C:/Users/Public/gpu_ssh/key -o UserKnownHostsFile=C:/Users/Public/gpu_ssh/known_hosts -o IdentitiesOnly=yes -p 32302 root@203.0.113.30
```

**`UnicodeEncodeError: 'cp949'` — 한글 출력에서 죽는다**

스크립트 상단에 다음을 넣는다.

```python
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
```

**`image file is truncated` — 학습 중 이미지 로드 실패**

전송이 중단되어 잘린 JPG가 섞였다. `work/scan_images.py`로 목록을 만들고
학습에서 제외한다. `LOAD_TRUNCATED_IMAGES`로 강제 로드하면 잘린 부분이 회색으로
채워져 결과가 오염되므로 쓰지 않는다.

---

## 문서

| 문서 | 내용 |
|---|---|
| [CONVENTION.md](CONVENTION.md) | 개발 규칙 |
| [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) | 목적·범위·데이터 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 시스템 구조 |
| [HANDOFF.md](HANDOFF.md) | 인수인계 운영 방식. 실제 내용은 `HANDOFF_*.md` (담당자별) |
| [AGENTS.md](AGENTS.md) | Codex 지침 |
| [CLAUDE.md](CLAUDE.md) | Claude 지침 |
| [모델_실험_결과.md](모델_실험_결과.md) | 실험 5건의 측정값과 결론 |
| [데이터베이스_설계서.md](데이터베이스_설계서.md) | **v1.5 · 11테이블 · 결함 코드 9종** — ERD · 테이블 정의 · 접근 제어 · 주요 질의. DBMS는 PostgreSQL + pgvector. 실행·시드·API는 [backend/README.md](backend/README.md) |
| [GPU서버_사용법.md](GPU서버_사용법.md) | GIST GPU 서버 접속·실행·복구 |

**정의서·명세서·가이드 등 문서 자료는 저장소에 넣지 않는다.** 노션과 공유
드라이브로 관리한다.

기준 문서는 두 개다.

| 문서 | 무엇을 정하는가 |
|---|---|
| `요구사항_정의서_명세서_v2.3_정본.docx` (2026-09-14) | 데이터 경계(BR-01) · 측정 정의(B-6) · 모델 조건 |
| `REQUIREMENTS_v2.md` (2026-09-18) | 계정·역할·담당 공정 · TASK · 화면(B-7) · FR/NFR/AIR |
| `USER_SCENARIOS_v2.md` (2026-09-18) | 화면별 사용자 흐름 US-01~US-17 |

두 기준 문서가 **BR-01과 B-6에서 서로 다르다.** 어느 쪽을 따르는지는
[PROJECT_CONTEXT.md](PROJECT_CONTEXT.md)의 "확인이 필요한 사항"을 먼저 읽는다.

노션 허브: https://humane-spoon-f29.notion.site/3b01122f259380a992f1e2e5d125ad99
