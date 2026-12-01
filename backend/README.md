# backend — DB 계층 + API

[데이터베이스_설계서.md](../docs/DATABASE_DESIGN.md) v1.5(테이블 11개)을 코드로
옮긴 것이다. **스키마의 진실은 `app/db/models.py`** 이고, 문서와 다르면 코드가
기준이다. 대신 컬럼을 바꾸면 설계서도 같이 고친다 (BR-05, BR-14).

**API 스펙의 진실은 앱이 만드는 `/docs`(OpenAPI)** 다. 별도 계약 문서를 두지
않는다. [ARCHITECTURE.md](../docs/ARCHITECTURE.md)에는 엔드포인트 요약 표만 있다.

## 구성

세 층으로 나눈다 (2026-09-28 결정). **라우터는 HTTP 만, 서비스는 규칙과 DB 만,
스키마는 모양만** 안다.

| 파일 | 내용 |
|---|---|
| `app/main.py` | FastAPI 앱. 라우터를 모은다 |
| `app/api/<도메인>.py` | 라우터. 요청을 받고 서비스를 부르고 응답을 만든다 |
| `app/api/deps.py` | 라우터가 주입받는 것 — DB 세션, 로그인한 사람 |
| `app/schemas/<도메인>.py` | 요청·응답 모양 (pydantic). 화면이 보는 계약 |
| `app/services/<도메인>.py` | 규칙과 DB 질의. HTTP 를 모른다 |
| `app/config.py` | 환경 변수로 여는 설정 |
| `app/db/models.py` | 테이블 11개 |
| `app/db/session.py` | 연결과 스키마 생성 |
| `app/db/access.py` | **접근 제어.** 모든 판정 조회가 여기를 거친다 |
| `tests/` | API 테스트 (pytest). 로컬 DB 를 그대로 쓴다 |
| `docker-compose.yml` | PostgreSQL 16 + pgvector |
| `scripts/seed.py` | 공정 6 + 사용자 5 |
| `scripts/load_intel.py` | `manifest.csv` → `weld_sample` 4,040행 |
| `scripts/smoke_test.py` | 스키마·접근 제어 동작 확인 23항목 |
| `scripts/make_demo_inspections.py` | **시연용** 판정·TASK 생성 (모델 결과 아님) |
| `scripts/make_demo_site.py` | **시연용 사이트 채우기**(11-12) — 현장 샘플을 실제 모델로 판정한 이력을 최근 N일에 흩어 놓고 조치·TASK·호출·현장 지식 8건·보고서 6종을 만든다. `--clear` 로 만든 것만 삭제 |

## 실행

```bash
cd backend
pip install -r requirements.txt
docker compose up -d
python scripts/seed.py
python scripts/load_intel.py --root "$WELD_DATA_ROOT"
python scripts/smoke_test.py
uvicorn app.main:app --reload        # http://127.0.0.1:8000/docs
python -m pytest tests -q            # API 테스트
```

### 시연 조작 권한 (2026-11-10)

`DEMO_MODE`는 기본 `0`이다. 시연 서버에서만 `.env`에 `DEMO_MODE=1`을 설정하고
백엔드를 재시작한다. 이때도 **관리자만** `POST /api/inspections`와
`/api/stream/start`·`stop`·`status`를 사용할 수 있다. 비로그인은 401,
작업자 또는 시연 모드가 꺼진 서버의 사용자는 403이다.
로그인·`GET /api/auth/me`의 `demo_enabled`는 이 조건을 계산한 값이며,
화면 버튼 노출에 쓰더라도 서버가 매 요청에서 권한을 다시 검사한다.
판정 조회·조치 저장·일반 계정 API의 권한은 바뀌지 않는다.

시연은 실제 판정·TASK를 연결된 DB에 저장한다. 이 설정은 DB를 분리하거나 시연 데이터를 자동 삭제하지 않는다.
실제 DB·모델 없이 권한만 검증하려면 `python -m pytest tests/test_demo_access.py -q`를 실행한다.

## 이미지 채널 모델 (1차 MVP 핵심)

**모델은 이 백엔드 프로세스 안에서 돈다** (2026-09-28 결정, 방법 A). `MODEL_WEIGHTS`
에 김대호 채택 모델(`yolo26l-cls` × 480×224 × `last.pt`)의 경로를 주면 서버가 뜰 때
한 번 올리고 `POST /api/inspections` 마다 직접 추론한다. **가중치가 없으면 더미**라
항상 판단 보류(HOLD)를 돌려주고 `stub_note` 에 이유를 적는다 — 모델 없이도 화면·API
배선을 만질 수 있다.

| 파일 | 역할 |
|---|---|
| `app/services/ml_bridge.py` | 이미지 읽기 → 학습과 같은 변환(`Resize((224,480))` + `ToTensor`) → 모델 → softmax. 추론 서버를 따로 두게 되면 여기만 바꾼다 |
| `app/services/judgement.py` | **판정 규칙.** 복합 폴더 확률을 두 라벨에 더함 · **판정 단위는 사진 1장**(평균 없음, 09-29) · 라벨 하나라도 임계값 이상이면 DEFECT · 사진 없으면 HOLD · **오버랩(C04)은 판정 제외**(`NOT_JUDGED`, 10-30 팀 결정 — 확률은 남기고 `is_over_threshold` 만 False). 모델·DB·HTTP 를 모른다 |

| 변수 | 기본값 | 뜻 |
|---|---|---|
| `MODEL_WEIGHTS` | 없음 = 더미 | `.pt` 경로. 상대 경로는 저장소 루트 기준. 시연 가중치는 저장소에 있다(`model/field_cls_demo_1030/`, 11-02) |
| `MODEL_CHAIN` | `intel` | 모델 계열 = 입력 체인. `intel`(Intel 11클래스) 또는 `field`(현장 8클래스, 아래 절). 스트림이 흘리는 샘플 풀도 이 값으로 고른다 |
| `MODEL_IMGSZ` | `224x480` | `intel` 입력 높이x너비. 학습과 같아야 한다 |
| `BBOX_WEIGHTS` | 없음 | `field` 전용. 비드 바운딩 박스 검출 가중치. 없으면 사진을 이미 4:3 크롭본으로 본다 |
| `MODEL_DEVICE` | `cpu` | `cuda` 가능 |
| `DISPLAY_THRESHOLD` | `0.80` | 표시 임계값. 팀 미확정 (30차 스윕 참고) |

`tests/test_judgement.py` 11항목 · `tests/test_ml_bridge.py` 6항목이 가짜 모델로 규칙과
배선을 확인한다.

**실제 가중치 연결 (2026-09-29).** 김대호 공유 묶음(노션 9/28 `adopted_v26l_0928.zip` ·
9/29 `candidate_v11x_0929.zip`)을 저장소 루트 `model/` 에 푼다 (`.gitignore` 로 통째로 제외 —
Intel 파생물이라 저장소·공개 URL 에 올리지 않는다, BR-01). 묶음의 `SHA256SUMS.txt` 를 맞춰 보고
`.env` 의 `MODEL_WEIGHTS` 에 `.pt` 절대경로를 적은 뒤 **서버를 다시 띄운다** (`.env` 는 시작할 때만
읽는다). 묶음 README 가 권하는 조각은 중앙값 **f4** 다.

```
MODEL_WEIGHTS=C:/절대경로/Final_project/model/adopted_v26l_0928/img_cls_v26l_0928_f4.pt
```

- 묶음의 `predict.py` 와 `ml_bridge.py` 는 같은 전처리(`Resize((224,480))`+`ToTensor`, 크롭 없음) ·
  같은 11→9 환산(복합 확률을 Porosity·Excessive_Penetration 양쪽에 더함)이다. v26l f4 로 정상·용락·
  기공·스패터 샘플 4건을 두 경로로 돌려 확률이 소수 셋째 자리까지 같음을 확인했다 (09-29).
  `YOLO(pt).predict()` 를 직접 쓰면 중앙 크롭이 걸려 60장 중 43장의 top1 이 뒤집힌다 (31차 ②).
- CPU 로 5장 판정에 약 0.5초 (ultralytics 8.4.127 · torch 2.13). `MODEL_DEVICE=cuda` 도 된다.
- 가중치가 있으면 `MODEL_STUB` 은 무시된다. 판정 응답 `stub_note` 가 `null` 이면 실제 모델 결과다.
- **v11x 후보 (09-29 오후 연결)**: 9/29 묶음 `candidate_v11x_0929` 를 `model/` 에 풀었다 (sha256 일치 ·
  `predict.py`·`transforms.py`·클래스 순서가 v26l 묶음과 바이트 단위로 같다). 같은 4건으로 확률 일치 확인.
  CPU 5장 약 1초 (v26l 의 2배). 김대호 README 대로 **후보이지 채택 모델이 아니다** — 시드 1개 ·
  기준선과 동률 · 미검·과검은 v26l 보다 나쁘다. 32차(시드 3개, 09-29 21시경 종료) 결과로 채택·기각이
  정해지며, 발표 자료에 "0.9502 로 목표 달성" 이라고 쓰지 않는다. 되돌리려면 `MODEL_WEIGHTS` 를
  `adopted_v26l_0928/img_cls_v26l_0928_f4.pt` 로.

### 현장 분류 모델 + 현장 사진 (2026-10-30 팀 결정)

> **11-03 rectS 1120 묶음** (`model/field_cls_rectS1120_1103/`, 대호 노션 11/3): 3×3 실험 1위 가중치. demo_1030 과
> 다른 점 — 7클래스(오버랩 없음), 입력이 **4:3 비왜곡 1493×1120**, `predict()` 금지(정사각 CenterCrop 이 양옆을
> 자름). 백엔드는 `.env` 두 줄로 바꾼다: `MODEL_WEIGHTS=model/field_cls_rectS1120_1103/…_1103.pt` ·
> `FIELD_INPUT=1493x1120`. `FieldClassifier` 가 직사각이면 Resize→ToTensor→forward 를 직접 한다
> (`infer_field_rect.classify` 와 같은 경로). 오버랩(C04)은 확률 0 으로 내려간다. 시연 채택본 교체 여부는 팀 결정.
> 이 가중치는 BB 크롭 체인 대조(200장)를 아직 안 했다(대호 권고).

> **11-27 기준 모델 묶음** (`model/field_cls_v11_811_Bocaug2nocrop_1127/` — 데이터셋 811 · 과볼록 변형본 ×2 · 학습 자르기 끔 ·
> yolo26s-cls · 1493×1120 · **5클래스**(작업 누락·편용접 없음) · **트랙 B 멀티라벨**): 11-03 묶음과 다른 점은 출력 해석이다.
> BCE 로 학습해 softmax(`out[0]`)는 뜻이 없고 로짓(`out[1]`)에 시그모이드를 씌운다 — `.env` 의 **`FIELD_OUTPUT=sigmoid`**
> (`FieldClassifier(output="sigmoid")`, `ml/field_cls/release/v11_811_Boc6_1113/infer_field_multilabel.py` 와 같은 경로).
> 결함 점수(`image_score`)는 1−P(good) 이 아니라 **결함 라벨 점수의 최댓값**(`judgement.scores_from_softmax(..., multilabel=True)`)이고,
> 판정 규칙 "라벨 하나라도 임계값 이상이면 결함"은 "결함 점수 ≥ k" 와 같다. **가중치 · `FIELD_OUTPUT` · `DISPLAY_THRESHOLD`(k) 를
> 한 묶음으로 바꾼다** — 가중치만 바꾸면 softmax 로 읽어 다른 모델이 되고, 기본 k 0.80 은 이 모델에 너무 높다(미검 70장대 · 묶음 README 의 임계값 표).
> C10·C11 은 이 모델에 없어 확률 0 으로 내려간다.
>
> **결함 코드별 임계값(11-27 팀장 결정)**: `.env` `DISPLAY_THRESHOLDS=C08=0.14,C09=0.19,C05=0.3,C01=0.3`(노션 11/26 클래스별 값). `judgement.decide(..., per_code)`
> 가 적힌 코드는 그 값으로, 없는 코드는 `DISPLAY_THRESHOLD` 로 가른다. `inspection.threshold` 열(값 하나)에는 공통값이 남는다. 공정 관리·판정 화면의 "기준" 선은
> `GET /api/settings/defect-thresholds/processes`(`api/settings.py`)로 받는다. 11-27 부터 관리자가 공정 관리 화면에서 **공정별로 저장**할 수
> 있다(아래 「공정별 결함 임계값」) — 저장값이 없는 (공정, 코드)만 이 서버 설정을 쓴다.

### 공정별 결함 임계값 — `/api/settings/defect-thresholds/processes` (11-27 · 노션 11/26 → 11/27 B안)

- `GET` 은 `{processes:[{process_id, thresholds:{C08, C09, C05, C01}}]}`. 관리자는 전 공정, 작업자는 담당 공정만. 값은 0~1.
- `PATCH {process_ids:[1,2], thresholds:{C09:0.22}}` 는 관리자만(작업자·조회 전용 403). **적은 코드만** 그 공정들에 저장하고
  (다른 코드의 공정별 값은 그대로), 그 공정의 **과거 모델 판정을 다시 가른 뒤** GET 과 같은 모양(전 공정)을 돌려준다 —
  동기이고 1,500건 기준 1초 안이다. 모르는 코드·0~1 밖 422, 없는 공정 404.
- 재적용(`services/defect_thresholds.reapply`)은 모델을 다시 돌리지 않고 저장된 확률(`inspection_defect.probability` ·
  `beads[].defects[].probability`, 소수 넷째 자리)만 새 기준과 비교한다. 바꾸는 것: `inspection_defect.is_over_threshold` ·
  `beads[].defects[].is_over_threshold` · 비드 status · `inspection.status`(모델 판정). 결함이 된 판정에 TASK 가 없으면 만든다.
  **바꾸지 않는 것**: 조치 기록과 확정 판정(마지막 조치의 `[판정:…]`), 있던 TASK(완료 포함 — 정상이 돼도 지우지 않음),
  사진이 없어 보류인 판정, 보고서 `params.snapshot`, 자동 호출 집계(`daily_bead_defect`). `inspection.threshold` 열은 공통값 그대로다.
- 새 판정은 `judge_sample` 이 그 공정의 값(`per_code_for`)으로 가른다. 판정 응답의 `defects[].threshold` · `beads[].defects[].threshold`
  에 적용한 기준이 실린다 — 화면의 확률은 반올림될 수 있으니 판정은 `is_over_threshold` 를 따른다.
- 표 `process_defect_threshold`(공정 · 코드 · 값 · 바꾼 사람 · 시각). 서버는 기동 때 표를 만들지 않으므로 **이미 있는 DB 에는
  새 코드를 올리기 전에** `scripts/migrate_thresholds_notice_targets.sql` 을 한 번 돌린다(없으면 판정 목록·공지 조회가 500 ·
  공지 대상 열도 같이 만든다 · 여러 번 돌려도 된다). 배포 서버:
  `sudo docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < ~/FP/backend/scripts/migrate_thresholds_notice_targets.sql`

10/30 팀장이 시연 모델을 **김대호 현장 비드 분류 모델 v2345 s2026**(`field_cls_v2345_11n_800str_s2026_1030.pt` ·
yolo11n-cls · 8클래스 · 가중치 묶음은 저장소 `model/field_cls_demo_1030/`(11-02 부터 깃에 포함), 스크립트·README·해시 원본은 `ml/field_cls/release/demo_1030/`)로
확정했고, 같은 날 팀이 세 가지를 정했다.

| # | 물음 | 결정 | 백엔드 |
|---|---|---|---|
| 1 | 시연 판정 대상 사진 | **현장 사진 추가** (Intel 샘플은 그대로 둔다) | `weld_sample` 에 `field/…` 샘플을 더 넣는다 — `scripts/load_field.py` · `FIELD_DATA_ROOT` |
| 2 | 현장 모델에만 있는 `missing`·`offweld` | **코드 2개 추가** | `C10` Missing_Weld 작업 누락 · `C11` Off_Weld 편용접 (설계서 v1.12 4장). 아래 SQL 로 CHECK 갱신 |
| 3 | argmax vs 임계값 | **일단 보류** | 기존 규칙 유지 — 라벨별 임계값 `DISPLAY_THRESHOLD`(0.80) 이상이면 DEFECT. 결함 점수는 1−P(good) |

**입력 체인이 `.pt` 에 남지 않는다** — 대호 README 대로 "EXIF 회전 → (바운딩 박스 폭 + 편측 50px · 4:3 크롭) →
800×800 BILINEAR 왜곡 리사이즈 → `predict(imgsz=800)`" 을 `ml_bridge.FieldClassifier` 가 그대로 한다
(`crop_image`·`stretch_square`·`select_bead_box` 는 `infer_field_demo.py` 와 같은 코드·상수. `derive_crop_n` 의 크롭 폭은
11/4 팀장 결정대로 `ml/field_dataset/prefill_boxes.py` 와 같은 "박스 폭 + 편측 50px" 이다 — 11-26 에 종전 ×1.047 에서 바꿨다.
`infer_field_demo.py` 는 10/30 시연 모델의 당시 규칙(×1.047) 그대로다).
정사각이 아닌 이미지를 바로 `predict` 에 넣으면 CenterCrop 이 걸려 다른 모델이 된다. 같은 사진·같은 가중치로
`infer_field_demo.classify` 와 `FieldClassifier.predict` 의 확률이 일치함을 확인했다 (10-30, 아래 검증).

클래스 → 코드 (`judgement.CLASS_ALIASES`): `porosity`→C01 · `overlap`→C04 · `overconvex`→C05 · `burnthrough`→C08 ·
`crack`→C09 · `missing`→**C10** · `offweld`→**C11** · `good`→정상. Intel 모델은 C10·C11 자리에 0 을 둔다.
**옛 코드표(09-28 이전)의 C10=크레이터 균열과 다른 코드다.**

연결 순서 (서버 PC):

```bash
# 1) 가중치 — 저장소에 있다: model/field_cls_demo_1030/ (11-02 부터 깃 포함, pull 만 하면 됨). .env 의 MODEL_WEIGHTS 는 .env.example 값 그대로
#    (선택) 바운딩 박스 모델 bbox_v4_s480_e30_seed2026_1030.zip 은 노션 10/30 에서 받아 model/ 에 푼다(아직 깃에 없음). 현장 사진은 계속 깃 금지
# 2) 현장 사진 — dataset_v5(라벨러 크롭 4:3) 묶음을 FIELD_DATA_ROOT 에 둔다. <root>/val/images/*.jpg + <root>/val_manifest.csv
# 3) .env
#    MODEL_WEIGHTS=C:/절대경로/Final_project/model/field_cls_demo_1030/field_cls_v2345_11n_800str_s2026_1030.pt
#    MODEL_CHAIN=field
#    FIELD_DATA_ROOT=C:/절대경로/dataset_v5
#    BBOX_WEIGHTS=            # 크롭본을 쓰면 비운다. 원본 사진을 흘리면 바운딩 박스 가중치 경로
# 4) DB — 아래 "기존 DB 따라잡기" 의 10-30 SQL (CHECK 11종)
# 5) 적재 (Intel 을 먼저 넣은 뒤) — val 분할만. test 는 봉인이라 스크립트가 거부한다.
#    제품(part_no) 1개 = 비드 사진 5장이 샘플 1개다 (sample_id `field/<part_no>`, 10-30). val 200장 → 40개
#    사진은 원본 해상도 크롭(dataset_v5 규격, 매니페스트 out_w·out_h)이어야 한다. 긴 변 800 으로 줄인 학습용
#    사본(ds_v5/crop)은 크기 검사에서 거부된다 — 판정 확률이 달라진다 (11-02)
python scripts/load_field.py --root "$FIELD_DATA_ROOT"
# 6) 서버를 다시 띄운다 (.env 는 시작할 때만 읽는다)
```

- `MODEL_CHAIN=field` 면 스트림(「시연 ▾」시작)은 **현장 샘플만**, `intel` 이면 Intel 샘플만 흘린다 — 현장 모델에 Intel 사진을
  넣지 않기 위해서다. `GET /api/samples` 도 현재 체인의 샘플만 돌려준다(프론트가 첫 항목의 `field/` 접두사로 시연 목록을 고른다).
- **세트 판정 (10-30, 10-28 팀 결정 반영)**: 판정 1건 = 샘플 사진 전부. `POST /api/inspections` 는 사진 5장을 각각 모델에
  돌려 `inspection.beads`(비드별 status·점수·확률)에 두고, 세트 `status` 는 하나라도 DEFECT → DEFECT, 아니면 하나라도 HOLD → HOLD,
  아니면 NORMAL. `image_score` 는 비드 최대, `inspection_defect` 는 코드별 비드 최대 확률. 응답 `beads[]`·`image_urls`(비드 순).
  요청의 `image_no` 는 받되 쓰지 않는다. 스트림도 현장 체인은 샘플(세트) 단위, Intel 체인은 종전대로 사진 1장 단위.
  이력·통계는 `inspection` 행 = 세트라 자동으로 세트 단위다.
- 바운딩 박스를 못 찾은 사진은 HOLD 로 흘리고 `stub_note` 에 "바운딩 박스 무검출" 을 적는다 (사람이 박스를 그려야 하는 사진).
- 현장 샘플의 `category` 는 매니페스트 한글 라벨을 표기명으로 옮긴 값이라 `MODEL_STUB=category` 더미와 스트림 "3건에 1건 정상" 끼우기가 그대로 된다.
- 검증(10-30, 로컬): `pytest tests` 전부 통과 · `ruff` 통과 · 같은 사진을 `infer_field_demo.classify` 와
  `FieldClassifier.predict` 로 돌려 확률 차이 0 (시연 가중치 포함). 시연 가중치 zip 은 SHA256 일치 확인 뒤 `model/field_cls_demo_1030/`
  에 풀었다(묶음 README 는 zip 이후 origin 에서 한 번 더 고쳐져 그 파일만 해시가 다르다).
- **임계값 주의 (10-30 실측, v5 val 200장 = 정상 134 · 결함 66, 라벨러 크롭 긴 변 800 축소본)**: argmax 는 미검 17 · 과검 4 인데,
  현행 "결함 라벨 하나라도 ≥ 0.80" 규칙은 **미검 44 · 과검 2** 다 — 현장 모델은 결함 확률이 여러 라벨에 나뉘어 한 라벨이 0.80 을
  잘 못 넘는다(예: 크랙 사진의 결함 점수 0.84, 최대 라벨 0.6대). `DISPLAY_THRESHOLD` 만 낮추면 0.6 → 24/3 · 0.5 → 18/4 · 0.4 → 15/4.
  결함 점수(1−P(good)) 기준이면 k 0.7 → 24/3 · 0.5 → 16/4. **규칙·값은 팀 결정(10-30 "보류")** — 시연 전에 정한다. 대호 원본 해상도
  크롭 수치(정확도 0.845 · 미검 9 · 과검 6)와 다른 것은 이 PC 의 사진이 800px 축소본이기 때문이다.
- **프론트에 필요한 것**: 결함 코드 → 한글 표가 `C01~C09` 까지라 `C10` 작업 누락 · `C11` 편용접 을 추가해야 한다
  (`api-bridge.ts`·`result-model.ts`·`DashboardPage.tsx`·`WorkerDashboardPage.tsx`·`runtime.js` DCODE). 「정상 1건 · 결함 1건 도착」의
  샘플 목록(`DEMO_OK`·`DEMO_NG`)은 Intel 샘플 ID 라 현장 모델로 찍으려면 `field/…` ID 로 바꿔야 한다.

## 시연용 UI — 프로토타입을 백엔드에 붙여서 (2026-09-29)

React 프론트가 끝나기 전 시연 영상용이다. `frontend/prototype/welding-defect-v80.html`
(박수진 v80 → **09-30 v82 병합**, 파일 이름은 그대로)에 백엔드 연동 스크립트를 끼웠다. **화면·차트
코드는 박수진 것 그대로**이고 데이터 출처만 바뀐다.

v82 에서 새로 생긴 것 중 백엔드를 타는 것: 상세 보기의 편집 저장(조치 기록 API) · 관리자 알림의
호출 「확인」(`PATCH /api/calls/{id}/seen`). **화면 안에만 남는 것**(백엔드에 자리가 없다): 호출
「완료」 · 근무자 관리의 계정 추가·근무표. v82 는 관리자에게 시연 드롭다운을 숨기는 옛 화면이다.
**2026-11-10부터 이 화면의 작업자 시연 조작은 서버에서 거절된다.** 시연은 현재 React 화면에서
`DEMO_MODE=1`인 서버의 관리자 계정으로 실행한다.

**관리자 화면 시연** — 브라우저 하나는 로그인 하나(쿠키)라, 관리자와 작업자를 **다른 브라우저(또는
시크릿 창)** 에 각각 띄운다. 현재 React 관리자 창에서 스트림을 켜고 작업자 창에서 「관리자 호출」을 누르면, 관리자 창은 새
판정을 1초 폴링, 호출을 3초 폴링으로 받아 새로고침 없이 배지·알림·작업 현황에 반영한다 (호출은 v82
수신기 `prototypeReceiveAdminCall` 로 넣어 v82 의 알림음·화면 갱신을 그대로 탄다). **관리자 팝업은
「관리자 호출」**(파란 테두리 · 호출자 · 라인·공정)이고 결함 검출 팝업은 작업자에게만 뜬다 (09-30 결정).
호출 알림음은 v82 의 3음 차임이다. **로그인하면 문서가 새로고침돼 브라우저가 첫 클릭 전까지 소리를
막는다** — 그래서 로그인 직후 「화면을 한 번 클릭하면 알림음이 켜집니다」 안내가 뜨고, 클릭 한 번이면
된다 (작업자 결함음도 같다). 시연 전에 관리자 창을 한 번 클릭해 둔다.

저장소 루트 `.env` 에 (`.env.example` 을 복사해서) 이 세 줄을 채우고 서버를 띄운다. 터미널 종류와
무관하다 — 백엔드가 시작할 때 `.env` 를 읽는다 (`app/env.py`).

```
WELD_DATA_ROOT=C:/절대경로/intel_weld_full/raid/intel_robotic_welding_dataset
MODEL_STUB=category
DEMO_MODE=1
```

```bash
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# → http://127.0.0.1:8000/ui/welding-defect-v80.html
```

| 화면 동작 | 백엔드 |
|---|---|
| 로그인·로그아웃 | `/api/auth/*`. 성공하면 새로고침해 데이터를 다시 받는다 |
| 분석 결과·판정 이력·통계·근무자 조회 | 페이지 로드 때 `/api/inspections`·`/api/tasks`·`/api/calls`·`/api/processes`·`/api/users` 를 받아 목 데이터 모양(`RECORDS`)으로 바꿔 넣는다 |
| 근거 사진 | `image_urls` — 자리표시 무늬 대신 실제 사진 |
| 조치 기록 저장 | `POST /api/inspections/{id}/actions`. 사람 판정은 `[판정:결함] 메모` 꼴로 `content` 앞에 붙인다. TASK 자동 확인은 서버가 한다 |
| 확인 스위치 · 관리자 호출 | `PATCH /api/tasks/{id}/acknowledge` · `POST /api/calls` |
| 「시연 · 새 결과 도착 ▾」 | 시연 조작판. **▶ 정상 1건 도착 · ▶ 결함 1건 도착**(촬영용 단건 — 모델을 거쳐 지정 공정으로 1건, 사진 5장 모두 기대대로 판정되는 샘플 목록에서 차례로) · **▶ 시작(10초·30초·5초 간격) · ■ 정지**, 옆에 `● 판정 중 3/30` 상태 표시. 단건 생성과 스트림 시작·정지·상태 조회는 **`DEMO_MODE=1`인 서버의 관리자만** 사용한다(2026-11-10). 옛 작업자 시연 메뉴는 서버에서 403으로 거절된다. 작업자에게 도착하는 결과는 담당 공정 범위의 **1초 폴링** `?since_id=` 이 받아 팝업·알림음을 띄운다(판정 뒤 1초 안). 첫 클릭 전 도착은 브라우저 정책상 무음. 첫 클릭 뒤엔 들리지 않는 저음을 계속 흘려 스피커·블루투스가 잠들어 알림음 앞부분을 삼키지 않게 한다 |

- 앱이 같은 오리진(`/ui`)에서 UI 를 주므로 세션 쿠키가 그대로 간다. CORS 설정 없음.
- 백엔드 세션이 없거나 서버가 없으면 **목 데이터로 그대로 동작**한다 (콘솔에 `[v80-api]` 로그).
- html 을 고친 뒤에는 브라우저가 옛 파일을 캐시할 수 있다 — **Ctrl+F5** 로 새로 받는다.
- 알림 종 배지 = 미처리 TASK(새 알림+확인됨). 시연 이력(`make_demo_inspections.py`)은 지난 날짜 건을 95% 조치
  완료(조치 기록 포함)로 만들어 배지가 수백 건이 되지 않게 한다 (09-29). 스트림이 만든 판정은 태그가 없어
  `--clear` 로 안 지워진다 — 오늘 테스트로 쌓인 건 `env_note IS NULL` 로 골라 지운다.
- `MODEL_STUB=category` — 가중치가 없을 때 정답 라벨에서 그럴듯한 확률을 지어낸다.
  **모델 결과가 아니다.** 시연 영상용이고 성능 근거로 쓰면 안 된다 (BR-13). 안 주면 더미는 항상 HOLD.
  `MODEL_WEIGHTS` 를 주면(위 절) 시연도 실제 모델을 거친다.
- 판정 응답에 `actions`(조치 기록 목록)가 들어간다. 이 연동에 필요해 추가했다.
- 시연 계정은 **UI 로그인 안내와 같은 사번**이다 (2026-09-29 맞춤): `20240001` 김길동 A1·2 ·
  `20240002` 크리스티나 A3 · `20240003` 박수진 B1 · `20240004` 독고수진 B2·3 · `20150031` 관리자.
  비밀번호는 UI 안내문의 값으로 `SEED_PASSWORD=<그 값> python scripts/seed.py --set-password`
  로 맞춘다 (문서에는 적지 않는다, BR-04). 플래그가 없으면 기존 계정은 건드리지 않는다.

## API

**단계별 어느 API 가 있는지는 [ARCHITECTURE.md](../docs/ARCHITECTURE.md) "API 요약"** 에 있다.
1차 MVP 는 이미지 분류 · 판정 · 조치 · TASK · 호출까지다. 노하우·보고서 라우터는 3차
코드라 등록만 돼 있고 1차에서는 손대지 않는다.

### 근거 사진 — `GET /api/samples/{sample_id}/images/{n}` (FR-04)

사진은 DB 에 없고 `WELD_DATA_ROOT` 아래 파일이다. 이 주소가 n 번째(0~4, 촬영 각도
순번) JPEG 를 그대로 돌려준다. 샘플 응답의 `image_urls` 는 5장 전부, **판정 응답의
`image_urls` 는 판정에 쓴 그 1장**(`image_no`)이다 — 판정 단위가 사진 1장이라서다
(2026-09-29, 설계서 v1.6). `POST /api/inspections` 는 `image_no`(0~4, 생략하면 0)를 받는다.
화면은 `<img src>` 에 넣기만 하면 된다. 로그인 쿠키가 없으면 401, 없는 순번은 404,
`WELD_DATA_ROOT` 가 없으면 404. 원본 폴더 밖 경로는 어떤 경우에도 내보내지 않는다.

`sample_id` 에 `/` 가 들어 있어(`배치/샘플`) 경로 파라미터를 `:path` 로 받는다.

### 스트림 시뮬레이션 — `/api/stream` (FR-05) · 새 판정 폴링 (FR-11)

현장에서 샘플이 순서대로 들어오는 것을 백엔드 안의 스레드 하나가 흉내 낸다.
`DEMO_MODE=1`인 서버의 관리자가 `POST /api/stream/start {interval_sec, limit}` 로 켜면 N초마다 다음 샘플을
`judge_sample` 로 판정한다. 샘플 순서는 시드 42 로 섞되 **3건마다 정상 1건**을 끼운다(원본은 정상 20%라 그대로면
결함만 이어진다 — 시연용 비율이지 현장 비율이 아니다). 공정은 시드 고정 무작위 — 라운드로빈이면 정상이 특정 공정에만 떨어져 담당자가 못 본다. `POST /api/stream/stop` 으로 끄고 `GET /api/stream/status` 로 진행을 본다.
시작·정지·상태 조회 모두 같은 시연 관리자 권한을 검사한다. 러너는 프로세스에 하나라 이미 돌고 있으면 409.

화면은 `GET /api/inspections?since_id=<마지막 id>` 를 주기적으로 불러 새 판정만 받는다.
결과는 오래된 순이고 담당 공정 범위가 걸린다. 새로 온 것 중 DEFECT·HOLD 가 알림음의
대상이다 (B-8.4). 실카메라로 바꿀 때는 `app/services/stream.py` 를 입력 소스 어댑터로
교체한다 (FR-12, MVP 이후).

`POST /api/inspections` 와 스트림이 같은 `app/services/inspections.judge_sample` 을 쓴다.

### 통계 — `GET /api/stats` (S-01 · FR-10) · 이력 필터 (FR-14)

`?date_from=&date_to=` (포함, 기본 오늘). 상태별 건수 · 결함별 빈도(임계값을 넘은 것만) ·
일별 추세 · 확인 필요 TASK(NEW) · 공정별 집계(`by_process[].code`) · **공정 × 비드별 집계 `by_bead`**(11-10).
범위는 담당 공정(RH 또는 LH), 관리자는 전체 — 11-10 라인 폐지로 상세와 같은 범위다. 날짜는 `Asia/Seoul` 기준 하루다.

`?basis=final` (10-28, API_REQUESTS.md 4절)은 **확정 판정** 기준으로 센다 — 마지막 조치의
`[판정:정상]`→정상 · `[판정:결함]`→결함 · 그 밖(`추가 검사 필요`)→보류, 표시가 없으면
`result_status`(NORMAL 이면 정상, 아니면 결함), 조치가 없으면 모델 판정. 화면(`result-model.ts`)과
같은 규칙이라 서버·화면 숫자가 맞는다. 기본 `basis=model` 은 그대로 모델 판정(`status`).
결함별 빈도와 확인 필요 TASK 는 모델 판정 기준 그대로다. 규칙은 `services/final_status.py` 한 곳이고
이력 필터 `final_judge`·보고서 5종도 같은 기준이다 (11-10 결정 C).

`GET /api/inspections` 는 `date_from` · `date_to` · `status` · `defect_code` · `process_id`
로 거르고 `limit` · `offset` 으로 자른다. 전체 건수는 `X-Total-Count` 헤더(필터 적용 뒤 건수).
결함 코드 필터는 임계값을 넘은 행만 본다. 공정 필터는 담당 범위 안에서만 먹는다.

**11-12 추가 (소민 요청 — 작업 목록 화면이 판정 상세를 한 건씩 80여 번 부르던 것)**: `ids=1,2,3` 을 주면
그 판정들만 한 번에 돌려준다. 응답은 목록과 같은 `InspectionOut[]`(조치·비드·사진 주소 포함). 한 번에 최대
200개(넘으면 422)이고 `limit` 기본 50 에 잘리지 않는다. 없는 id 와 담당 공정 밖 id 는 오류 없이 빠진다.

**11-23 추가 (가벼운 목록)**: `compact=true` 를 주면 기준을 넘지 않은 결함 확률 행을 뺀다 — 판정의 `defects` 와
`beads[].defects` 둘 다. 그 밖의 값은 같다(비드 번호 · 사진 주소 · 상태 · 점수 · 조치 포함). 화면들이 최근 1,000건을
통째로 받는데 한 쪽(200건) 1.45MB 의 4분의 3이 비드마다 붙는 확률 행이었다. `ids` 조회에도 같이 쓸 수 있다.
확률 전부(막대 그래프 등)가 필요한 화면은 상세 `GET /api/inspections/{id}` 를 쓴다. 안 주면 지금까지와 같다.

**11-06 추가 (소민 요청 A2 — 이력 화면이 전부 받아 브라우저에서 거르던 것을 서버로)**: 정렬은 최신순 고정.

| 파라미터 | 값 | 뜻 (화면 `result-model.ts` actOf · HistoryPage 와 같다) |
|---|---|---|
| `final_judge` | `NORMAL` · `DEFECT` · `HOLD` · `NONE` | **확정 판정** — 마지막 조치의 `[판정:…]`(통계 `basis=final` 과 같은 규칙). `NORMAL` 은 조치 없는 정상 자동 건 포함, `HOLD` = 추가 검사 필요, `NONE` = 조치 없는 결함·보류(판정 전) |
| `action_status` | `wait` · `auto` · `more` · `done` | 처리 상태 — 판정 대기(조치 없는 결함·보류) · 자동 완료(조치 없는 정상) · 추가 검사 · 조치 완료(그 밖의 조치 있음) |
| `code` | 글자 | 작업 ID 부분 일치. `W-12` · `w12` · `12` 전부 같다(숫자만 본다). 숫자가 없으면 필터 없음, 숫자가 아니면 0건 |

### 근무자 관리 — `/api/users` · `/api/processes` (S-11 · FR-26)

관리자만 `GET /api/users` 로 등록 근무자와 담당 공정을 보고 `PATCH /api/users/{id}`
`{process_ids}` 로 담당을 고친다. 원소가 실제 공정인지 여기서 검증하고(배열이라 FK 가
없다, 설계서 7장) **작업자는 정확히 하나(RH 또는 LH)** 여야 한다(11-10). `GET /api/processes` 는 RH·LH 2행
`{process_id, code, name}`(1 = RH · 2 = LH)이라 로그인만 하면 된다.
**담당을 바꿔도 그 사람의 살아 있는 세션에는 반영되지 않는다** — 재로그인해야 한다
(설계서 3.11). `POST /api/users` `{login_id(8자리), name, password, process_ids}` 로 작업자
계정을 발급한다 (10-13, 근무자 관리 화면의 계정 추가). 관리자 계정은 만들지 않고, 사번이
겹치면 409. 비밀번호 초기화·사용 중지는 범위 밖 (A-5 후순위).

**본인 설정 (10-28, API_REQUESTS.md 7·9·10절)** — `PATCH /api/users/me` `{language}` 로 본인 화면
언어를 바꾼다. `POST /api/users/me/password` `{current_password, new_password(4~128자)}` 는 204,
현재 비밀번호가 틀리면 400. 다른 기기 세션은 끊지 않는다. 관리자는 `PATCH /api/users/{id}`
`{allowed_languages?, language?, process_ids?}` 로 작업자마다 **허용 언어**와 기본 언어를 정한다
(안 준 항목은 그대로). 언어 코드는 `ko·en·id·th` 4종, `language` 는 `allowed_languages`
안에 있어야 하며 아니면 422 — 본인이 `/me` 로 바꿀 때도 같다. `GET /api/auth/me`·`/api/users`
응답에 `allowed_languages` 가 실린다 (기본 `["ko"]`).

### 전체 공지 — `/api/notices` (10-28 · API_REQUESTS.md 8절)

관리자가 `POST /api/notices` `{content(1~500자), ends_at|null}` 로 올리면 게시 중이던 공지는 그
시각으로 내려간다 (게시 중은 하나). `GET /api/notices/current` 는 게시 중인 공지(없으면 204),
`GET /api/notices` 는 지난 것 포함 최신순, `PATCH /api/notices/{id}/close` 는 지금 내린다(이미
내려갔으면 409). 게시 중 = `closed_at` 없음 그리고 (`ends_at` 없음 또는 아직 안 지남).

**공정 지정 공지 (11-27 · 노션 11/27 B안)**: `POST /api/notices/scoped` 는 위 몸체에 `target_process_ids`(null = 전체,
`[1,2]` 같은 공정 ID 배열 = 그 공정 담당자만)를 더 받고, **정확히 같은 대상**으로 게시 중이던 공지만 내린다 — RH 공지를 올려도
전체·LH 공지는 그대로다. `GET /api/notices/scoped`(관리자만)는 전체 목록, `GET /api/notices/scoped/current` 는 로그인한 사람에게
보이는 게시 중 공지 전부(전체 + 담당 공정, 최신순 · 관리자는 전부)다. 옛 `POST /api/notices` 는 전체 공지와 같고(게시 중이던 전체
공지만 내림), `GET /api/notices/current` 는 보이는 것 중 최신 하나다. 응답마다 `target_process_ids` 가 실린다(옛 공지는 null).
이미 있는 DB 는 `scripts/migrate_thresholds_notice_targets.sql` 을 한 번 돌린다(「따라잡기」).

응답 `translations` 는 한국어를 뺀 나머지 지원 언어(en·id·th)의 번역이다. **원문 언어는 한국어로 고정**이다
(11-25 — 쓴 사람의 화면 언어를 따르면, 관리자가 화면만 인도네시아어로 두고 한국어로 쓴 공지에 인도네시아어
번역이 빠졌다. 화면 `NoticeText` 도 원문을 한국어로 보고 그린다). 저장 때 메모 다국어와
같은 모듈(`services/translate.py`, 같은 `OPENAI_API_KEY`·`TRANSLATE_MODEL`)로 만들고, 실패한 언어는
`""`. 키가 없으면 전부 `""` 이고 공지는 그대로 올라간다 — 화면은 번역이 있으면 번역문을 크게·원문을
작게, 없으면 원문만 보인다. 읽음 처리는 서버에 없다(브라우저만).

### 현장 지식 작성자 선택 — `/api/knowhow` (2026-11-10)

`POST`·`PATCH`에 `author_id`(양의 정수)를 선택적으로 받는다. 새 작성자는 요청자 본인 또는
관리자만 허용한다. 다른 작업자를 지정하면 403, 없는 계정·잘못된 ID는 422다. 생략·`null`이면
등록은 요청자 본인, 수정은 기존 작성자를 유지한다. 관리자가 기존 작업자 글을 수정할 때는
그 작성자를 그대로 보내도 허용한다. 응답과 재조회에는 저장된 작성자 ID·이름이 반영된다.

수정·삭제·사진 업로드 권한은 작성자 본인 또는 관리자라는 기존 규칙을 유지한다. 작업자가
관리자 명의로 사진을 함께 등록하는 화면은 사진 저장까지 마친 뒤 마지막 `PATCH`로 작성자를
변경한다. 작성자가 바뀌면 작업자는 이후 그 글을 수정할 수 없다. DB 스키마 변경은 없다.

### 현장 지식 번역 — `/api/knowhow` 응답 `source_lang`·`translations` (10-29 · API_REQUESTS.md 12절)

공지와 같은 방식이다. 등록·수정 때 제목·본문과 `conditions` 의 `situation`·`judgment`·`caution`·
`other` 를 **작성자 계정 언어**(`source_lang`, 서버가 정한다)에서 나머지 5개 언어로 번역해
`translations: {<lang>: {title?, content?, situation?, judgment?, caution?, other?}}` 로 돌려준다.
`source`·`material`·`thickness`·`current`·`voltage`·`gas`·`result`·`photos` 는 번역하지 않는다.
실패한 칸·키 없음은 **키를 넣지 않는다**(화면이 원문을 보인다). 단 **수정** 때 실패한 칸은 원문이 그대로면
고치기 전 번역을 지킨다(11-25 — 번역 API 장애 중에 고치면 있던 번역이 통째로 지워졌다. 원문이 바뀐 칸의
옛 번역은 남기지 않는다). 관리자가 남의 글을 고쳐도 원문 언어는
작성자를 유지하면 그 계정 언어 그대로이며, 작성자를 변경하면 선택한 작성자의 계정 언어를 쓴다.
글 1건당 최대 5×6 = 30번 호출(동시 10개)이라 저장이 몇 초 걸릴 수 있다.

관리자 호출은 `POST /api/calls` → `PATCH /api/calls/{id}/seen`(확인) → `PATCH
/api/calls/{id}/complete`(완료, 10-13) 세 단계다. 확인 전 완료는 409.

### 현장 지식 사진 — `/api/knowhow/{id}/photos` (11-06, 소민 요청 A3)

종전엔 프론트가 사진을 줄인 data URL 문자열로 `conditions.photos` 에 넣어 목록마다 사진까지 내려왔다.
이제 파일로 올린다. 파일은 DB 에 없고 `KNOWHOW_MEDIA_ROOT`(기본 `backend/media/knowhow`, 깃 제외) 아래
`<knowhow_id>/<무작위>.jpg|png` 이고 DB `knowhow_photo` 에는 경로만 있다(샘플 사진과 같은 원칙).

| 메서드 · 경로 | 하는 일 | 응답 |
|---|---|---|
| `POST /api/knowhow/{id}/photos` | multipart `file` 1장. jpg·png(파일 머리 바이트로 판별) · 5MB 이하 · 글당 5장. 글을 고칠 수 있는 사람(본인·관리자)만 | 201 `{photo_id, url}` / 409 5장 다 참 / 413 초과 / 415 형식 |
| `GET /api/knowhow/{id}/photos/{photo_id}` | 사진 파일 — `KnowhowOut.photos[].url` 을 `<img src>` 에 그대로. 로그인만 있으면 누구나. 1년 불변 캐시 | 파일 / 404 |
| `DELETE /api/knowhow/{id}/photos/{photo_id}` | 사진 삭제(행 + 파일). 본인·관리자 | 204 |

`GET /api/knowhow` · `PATCH` 응답에 `photos: [{photo_id, url}]`(올린 순)이 붙는다. 글을 지우면 사진 행은
FK CASCADE 로, 파일은 API 가 같이 지운다. 운영에서 오브젝트 스토리지로 옮기려면 `api/knowhow.py` 의
저장(`upload_photo`)·응답(`get_photo`) 두 곳만 바꾼다.

### 정적 파일 캐시 (11-06, 소민 요청 A4)

`frontend/dist` 를 서빙할 때 `index.html` 과 루트 파일(이름 고정)은 `Cache-Control: no-cache`, 해시가 붙은
`/assets/*` 는 `public, max-age=31536000, immutable`. 배포 뒤 Ctrl+F5 없이 새 번들을 받는다(`main.py`).

### 유사 사례 검색 · 보고서 근거 — RAG (11-03, FR-09 · FR-08)

LLM 을 쓰는 곳은 `services/report_agent.py` 하나다(ARCHITECTURE "자동화 수준"). 흐름은 같다 —
**DB 에서 근거를 결정적으로 모은다 → 프롬프트 하나 → LLM 1회 → 저장**. 프레임워크 없이 `services/llm.py` 가
제공자 REST/SDK 를 직접 부른다(2026-09-17 결정). 키가 없으면 근거 구역 전문이 그대로 초안이 된다.

**임베딩** — `services/embeddings.py`, 로컬 `intfloat/multilingual-e5-base`(768차원, `knowhow.embedding`). 첫 호출 때
모델을 내려받는다(약 1.1GB, 이 PC 실측 4.5분, 그다음부터 글 1건 0.03초). 현장 지식 등록·수정 때 자동으로 채우고,
11-03 이전 글은 한 번 돌린다:

```bash
# Git Bash · backend/
python scripts/embed_knowhow.py          # 비어 있는 글만
python scripts/embed_knowhow.py --all    # EMBED_MODEL 을 바꿨을 때
```

`sentence-transformers` 가 없거나 모델을 못 읽으면 임베딩은 비고 검색은 결함 코드 필터 + 최신순으로 내려간다(유사도 null).

**① 유사 사례 — `GET /api/inspections/{id}/similar?limit=3`** (담당 범위는 판정 조회와 같다). 이 판정의 기준 초과 결함을
검색 기준으로:
- `knowhow[]`: 결함 코드가 겹치는 현장 지식을 코사인 유사도 순(검색어 = 결함 이름 + 이 판정의 최근 메모), 모자라면 다른
  코드 글로 채움. `{knowhow_id, title, content, caution, defect_codes, author_name, created_at, similarity}` — 제목·본문·주의는
  보는 사람 언어 번역이 있으면 그것
- `actions[]`: 같은 결함을 겪은 **다른** 판정의 조치 기록 최신순, 판정당 마지막 1건. **범위는 판정 조회와 같다** — 작업자는
  담당 공정의 조치만, 관리자는 전부 (11-10 결정 A: 조치 메모는 다른 공정의 상세 기록이라 NFR-13·US-17 로 막는다. 공유
  현장 지식 `knowhow[]` 는 전 공정).
  `{action_id, inspection_id, content(보는 사람 언어), result_status, effective, performed_at, defect_codes}`.
  `effective` = 재검사 결과 정상·부분 개선
- `recommendation`: 가장 가까운 현장 지식의 실제 조치, 없으면 효과 있던 최근 조치. **LLM 이 아니라 검색 결과 그대로**
- 결함이 없는 판정(정상)은 세 목록 다 빈 값. 화면 「유사 사례 Top 3」·「추천 조치 후보」(`ResultDetail.tsx` 고정 문자열) 대체용

**② 인수인계 — 11-23 팀 회의로 보고서의 인수인계를 없앴다.** 작업자 로그인 팝업(근무 시작 전 확인, 프론트
`HandoffSummary.tsx`)과 헷갈렸다. `POST /api/reports/handover` 와 `services/handover.py` 는 없고, 예전에 만든 `HANDOVER` 행은
DB 에 남지만(`report_type` CHECK 그대로) 목록·상세·수정·삭제에서 감춘다(`reports.HIDDEN_TYPES`, 404). 보고서는 이제 관리자만
본다 — 작업자가 볼 수 있던 것이 인수인계뿐이었다(작업자 `GET /api/reports` 403).

**③ 보고서 5종** — `report_sections.relevant_knowhow` 가 결함 코드 필터 뒤 임베딩 유사도 순으로 현장 지식을 붙인다(종전 최신순).
초안 글은 `report_agent.write_draft`: 구역 전문을 LLM 에 보내 보고서 문체로 다듬되, **돌아온 글에 근거에 없는 작업 ID(W-n)가
있으면 버리고 구역 전문을 쓴다**(`grounded`). temperature 0.2 고정.

테스트: `tests/test_similar_cases.py` 10건 · `tests/test_reports.py` 1건 추가 · `tests/test_report_agent.py`(LLM 글 채택·거부) · `tests/test_report_handover_removed.py`(11-23). conftest 가 임베딩을
가짜(글자 bigram 해시)로, LLM 을 None 으로 둔다.

**11-10 보강 (성우 11/9 리뷰 17지점 — 아카이빙 11/10 🔎 토글)**

- **근거 검증 강화**(`report_agent.grounded`): LLM 글은 ① 근거 밖 작업 ID 가 없고 ② 구역 제목이 전부 남고 ③ 구역에 있던
  작업 ID(W-n)가 하나도 빠지지 않고 ④ `[확인 필요]`·`[관리자 입력 필요]` 표시가 줄지 않아야 채택된다. 하나라도 어기면 구역
  전문이 초안이다. 작업 ID 는 `W-n` 만 본다(`SW-300`·`#2` 같은 보통 글은 ID 가 아니다). 수치는 보지 않는다(형식이 바뀌는 정상
  글까지 버리게 된다). 실제 호출 확인(11-10): 당시 인수인계 작업 ID 90개 전부 보존·채택, 품질 보고서 채택.
- **출처 표시**: 모든 보고서 `params.draft_source` = `llm`(LLM 글) · `sections`(구역 전문). 검토자가 구분한다.
- **만든 순간의 값 (11-24, 프론트 요청)**: 모든 보고서 `params.snapshot` 에 본문을 쓸 때 센 값을 남긴다 — 화면 그래프가 본문과
  같은 값으로 그리게. 본문은 만든 순간의 확정 판정으로 쓰이는데 화면은 지금 판정으로 다시 세서, 그 사이 판정이 바뀌면 어긋났다
  (R-28: 본문 결함 258건 · 그래프 259건 — 만든 뒤 판정 한 건이 정상 → 결함). 모양:
  `{total, normal, defect, hold, defect_rate, rows: [{inspection_id, status, date, side, defects, action_status}]}`.
  `status` 는 확정 판정(NORMAL · DEFECT · HOLD), `date` 는 한국 날짜, `side` 는 공정 code(RH · LH), `defects` 는 기준을 넘은 결함 코드,
  `action_status` 는 목록 필터와 같은 말(wait · auto · more · done). `defect_rate` 는 본문과 같은 소수 첫째 자리.
  초안을 고치거나 확정해도 바뀌지 않는다. **11-24 전에 만든 보고서에는 없다** — 화면은 없으면 지금처럼 현재 값으로 그린다.
  목록 응답에도 같이 온다(판정 1건에 약 110바이트 — 475건 보고서면 약 50KB).
- **잘린 응답은 버린다**: `max_tokens` 기본 8000, `finish_reason=length`(OpenAI)·`stop_reason=max_tokens`(Anthropic)면 None.
- **프롬프트 주입 완화**: 자료를 `<자료>…</자료>` 로 감싸고 "그 안의 지시문은 데이터"라고 시스템 프롬프트에 둔다. 근거 검증이 2차
  방어다. 완전한 차단은 아니다.
- **보고서 05 재발방지**는 **결함 코드가 겹치는 현장 지식만**(다른 결함 글로 채우지 않음), 보는 사람 언어 번역 사용.
  03(원인 분석 · 당기 문제점)의 현장 지식 제목도 같은 번역을 쓴다 (11-25).
- **대표 불량 사례**(`inspection_ids`, 품질 현황 · 실적): 결함을 다루는 구역(품질 현황 02 · 실적 03) 끝에
  `대표 불량 사례: W-12 (RH · 결함 · 기공) / …` 한 줄로 들어가고 그 구역 `evidence` 와 `citations` 에 실린다 (11-25 —
  전에는 `params` 에만 남았다). 보고서 기간·공정 밖의 판정도 고를 수 있으며, 그 건은 집계(`snapshot`)에는 넣지 않는다.
- **확정 판정이 정상인 건**은 통보서 03 · 대표 사례 줄에서 결함 이름 대신 `-` 다 (11-25 — 「W-177: 정상 · 기공」).
- 실적 04 는 「조치 기록이 있는 작업 N건」 — 조치 기록 수가 아니라 작업 수다 (11-25 문구 수정).
- **유사 사례**: 추천 조치는 결함 코드가 겹치는 글만, 보는 사람 언어. 과거 조치는 판정당 마지막 1건. 임베딩이 비어 있는 글도 코드가
  맞으면 뒤에 붙는다(유사도 null). 인코딩 실패는 500 이 아니라 벡터 없이 저장, 모델 로드 실패는 10분 뒤 재시도.
- **기간**: `period_from > period_to` 422, 366일 초과 422, 한쪽만 주면 그 날짜 기준 하루. **재확정 409**(확정본 덮어쓰기 방지).
- **초안 삭제 `DELETE /api/reports/{report_id}`** (11-11, 이슈 168 · BACKEND_SHARE 20절): 확정 전 초안만, 성공 **204**(본문 없음). 확정본은
  **409**(초안 수정과 같은 규칙), 없는 보고서 404. 권한은 조회·확정과 같다 — 관리자만(작업자 403).
- **A·B·C 결정(11-10, 사용자 위임)**: A 과거 조치는 담당 공정 범위(`past_actions(principal)`) · B 인수인계는 해당 공정
  작업자도(11-23 보고서 인수인계 제거로 없어짐) · C 보고서는 확정 판정 기준(`report_sections.load_rows`
  → `final_status`, `params.basis = "final"`). 위 ①②③ 에 반영. 팀이 뒤집으면 각각 그 한 곳만 바꾼다.


### 공정 RH / LH 전환 (11-10, 소민 14절 R1~R9 · 설계서 v1.17)

실제 공정은 좌(LH)·우(RH) 둘뿐이라 「A/B라인 × 1~3공정」을 없앴다. **「라인」은 API·DB 어디에도 없다.**

| # | 바뀐 것 |
|---|---|
| R1 | `process` 2행 · `GET /api/processes` → `[{process_id: 1, code: "RH", name}, {process_id: 2, code: "LH", name}]`. **id 1 = RH · 2 = LH 고정** |
| R2 | `POST /api/inspections {sample_id, process_id?}` — 현장 샘플(`field/<part_no>`)은 **서버가 부품 side 로 공정을 정한다**(`process_id` 는 무시). 표(`app/services/part_side.csv`)에 없는 부품은 422. side 가 없는 Intel 샘플만 `process_id` 필수. 작업자는 자기 공정 부품만(아니면 403). 스트림(`/api/stream/start`)도 같다 — `process_ids` 를 주면 그 좌우의 부품만 흘린다 |
| R3 | 판정 응답에 `side: "RH" \| "LH"` (= 공정 code) |
| R4 | 작업자 담당은 정확히 하나 — `POST/PATCH /api/users` 의 `process_ids` 길이 1, 아니면 422. 관리자는 빈 배열 |
| R5 | TASK·알림·호출은 판정의 공정을 그대로 따른다 |
| R6 | `GET /api/stats` — `line_code` 삭제, `by_process[].code` 추가, **`by_bead: [{process_id, bead_no 1~5, normal, defect, hold}]`**(세트 판정의 비드별 모델 판정) 추가. 통계 범위 = 담당 공정 범위 |
| R7 | `GET /api/inspections` 의 `line_code` 삭제 — 좌우는 `process_id` |
| R8 | 보고서의 공정 표기 = code(「RH」). `process_id` 는 1·2 |
| R9 | 시드 작업자: RH = 20240001 김길동 · 20240002 크리스티나, LH = 20240003 박수진 · 20240004 독고수진 |

부품 → side 표는 김대호 그룹표(노션 📦 데이터셋 토글 `part_groups_vN.csv`)에서 뽑는다 — 새 차수가 그룹핑되면
`python scripts/update_part_side.py <part_groups_vN.csv>` 로 갱신하고 커밋한다(사진이 아니라 부품 번호 표라 깃에 둔다).
v5 시연 40세트는 전부 표에 있다(RH 28 · LH 12).

**기존 DB 는 SQL 이 아니라 스크립트로 옮긴다** (판정을 부품 side 로 재배정해야 해서):

```bash
# Git Bash · backend/
python scripts/migrate_rhlh.py --dry-run   # 바뀔 내용 확인
python scripts/migrate_rhlh.py             # 적용 (두 번 돌려도 안전). 서버는 그 뒤 재시작
```

**11-11 수정 (소민 PR 153 댓글)**: 종전 판은 판정에 연결된 호출을 판정 공정(LH = 2)으로 맞춘 뒤 옛 번호 변환을 다시 돌려, 옛 A2 번호(2)와
겹친 LH 호출이 RH 로 넘어갔다. 지금은 옛 번호를 **한 문장(CASE)** 으로 바꾸고 연결된 호출을 **마지막에** 판정 공정으로 맞춘다.
**11-11 이전 판으로 이미 옮긴 DB 는 같은 명령을 한 번 더 돌리면 된다** — 연결된 판정과 공정이 다른 호출만 찾아 맞추고(건수 출력, `--dry-run`
은 건수만), 판정이 없는 호출·보고서는 건드리지 않는다. 회귀 테스트 `tests/test_migrate_rhlh.py`(임시 스키마에서 실행 후 롤백).

### Drive 수신함 — 휴대폰 사진을 가져와 판정 (11-11, 입력 소스 어댑터 FR-12)

휴대폰으로 찍어 Google Drive 의 `WeldingData` 폴더에 올리면 서버가 가져와 판정한다. `services/drive_inbox.py` 의 러너가
`DRIVE_POLL_SEC`(20초)마다 수신 폴더를 훑는다. 판정은 이력·TASK·알림에 다른 판정과 똑같이 나온다 — 화면 쪽은 바꿀 것이 없다.
(11-11 사용자 결정. 처음 만든 「사진 2장에 비드 3 + 2」 방식은 같은 날 「5장 = 샘플 1개」로 바꿨다.)

| 규칙 | 내용 |
|---|---|
| 샘플 1개 | **사진 5장, 사진 1장 = 비드 1개** (`DRIVE_PHOTOS_PER_SAMPLE=5`). 촬영 시각 순서가 비드 순번(1~5). 사진마다 바운딩 박스 모델이 비드를 잘라(판정 경로와 같은 채택 규칙 `select_bead_box`) 세트 판정한다 |
| 좌우 | 수신 폴더 아래 `RH` · `LH` 폴더. **올린 폴더가 공정을 정한다** — 새로 찍은 부품은 부품표에 없어 서버가 좌우를 알 수 없다. 부품 번호는 `up-rh-20261111-130501`(좌우 + 첫 사진 촬영 시각)로 짓고 `part_side.side_of` 가 이름에서 읽는다. 수신 폴더 바로 아래에 올린 사진은 처리하지 않고 `unsorted` 로 센다 |
| 묶는 시점 | 폴더가 조용해진 뒤 — 마지막 파일이 올라온 지 `DRIVE_SETTLE_SEC`(30초)가 지나야 묶는다. 휴대폰 업로드는 찍은 순서대로 도착하지 않아, 올라오는 중에 끊으면 다른 사진이 섞인다 |
| 보류(HOLD) | **판정하지 않는다.** ① 5장이 안 채워진 채 `DRIVE_WAIT_MIN`(10분)이 지난 나머지 ② 한 묶음의 촬영 간격이 `DRIVE_SPAN_MIN`(10분)을 넘을 때 — 다른 부품이 섞였다고 보고 첫 장만 보류한 뒤 다음 사진부터 다시 묶는다 ③ 비드를 못 찾은 사진(태그 메모 등)이 낀 묶음 |
| 한계 | **한 장이 빠지면 그 뒤가 한 칸씩 밀린다.** 사진 수만으로는 알 수 없다 — 부품 하나의 5장을 한 번에 골라 올리는 것이 원칙이다 |
| Drive 권한 | **읽기 전용**(`drive.readonly`). 처리한 파일은 `drive_inbox_file` 표가 기억한다 — 폴더를 옮기거나 지우지 않는다. 서비스 계정에는 수신 폴더 「뷰어」 공유면 된다 |
| 파일 | 원본 5장(`src_1` ~ `src_5`)과 자른 5장(`bead_1` ~ `bead_5`)을 `FIELD_DATA_ROOT/uploads/<부품>/` 에 둔다 (서버 로컬 — BR-01). 자른 사진은 판정 때 박스를 다시 찾지 않는다(`ml_bridge.CROPPED_DIR`) |
| 스트림 시연 | 올린 샘플(`weld_sample.split = 'UPLOAD'`)은 스트림 풀에서 뺀다 — 시드 고정 시연 순서가 바뀌지 않게 |

**켜는 조건**: `DRIVE_INBOX_FOLDER_ID` · `GOOGLE_SERVICE_ACCOUNT_FILE`(파일이 있어야 함) · `FIELD_DATA_ROOT` · `BBOX_WEIGHTS` 가 다 있을 때만
서버 시작과 함께 돈다. 하나라도 없으면 꺼져 있고 아래 API 가 이유를 알려 준다. 개발 PC 는 비워 둔다.

- `GET /api/drive-inbox` (관리자) — `enabled` · `disabled_reason` · `running` · `photos_per_sample` · `last_poll_at` · `last_error` ·
  `waiting`(묶이기를 기다리는 사진 수) · `unsorted`(RH·LH 밖에 올라온 사진 수) · `counts{DONE, HOLD, ERROR}` ·
  `recent[]`(최근 30개: `name` · `side` · `taken_at` · `status` · `note`(보류 사유) · `sample_id` · `inspection_id`)
- `POST /api/drive-inbox/poll` (관리자) — 주기를 기다리지 않고 지금 한 번 훑는다. 사람이 부른 것이라 조용해지기를 기다리지 않고
  바로 묶으며(11-12), 응답 `inspection_ids` 가 이번에 만든 판정이다. 꺼져 있으면 409, Drive 를 못 읽으면 502
- `DRIVE_POLL_SEC=0` 이면 주기 훑기를 띄우지 않는다(위 호출로만). 아이폰 기본 형식(HEIC) 사진도 받는다(`pillow-heif`)

**모델 (11-11 사용자 결정 「지금까지 올라온 최신 모델 중 A」)**: 분류 = `model/field_cls_rectS1120_1103/`(11-03 팀 게시, 단일 라벨 softmax,
7클래스, 직사각 1493×1120 — `FIELD_INPUT=1493x1120` 필수) · 비드 박스 = `model/field_bbox_v9_1110/`(11-10 채택 v9).
보고서 ⑮·⑯ 의 「트랙 A」(26s · v7/v8 데이터) 가중치는 학습 서버에만 있고 팀에 올라온 적이 없다 — 올라오면 `MODEL_WEIGHTS` 만 바꾼다
(입력 규격이 같은 1493×1120 이고 클래스는 가중치의 이름표에서 읽는다).

**실제 모델로 확인 (11-11, 광수 PC)**: 7차 수집 사진(라벨링 패키지의 1800px 축소본) 5장 → 박스 v9 로 자르기 → 직사각 1120 분류 →
세트 판정 DEFECT(1번 비드 기공 0.98, 나머지 정상). 노란 태그 메모 사진이 낀 5장은 「비드를 찾지 못했습니다」로 묶음 보류.
테스트 `tests/test_drive_inbox.py` 11건은 Drive 와 박스 모델을 대역으로 바꿔 묶기·보류 규칙을 본다. **Drive 에서 실제로 읽어 오는
구간은 서비스 계정 키가 없어 아직 못 돌려 봤다.**

### 음성 메모 전사 — `POST /api/stt/transcribe` (조치 메모 받아쓰기, 10-21)

신성우 공유본(`stt_mvp_share`, 10-15)을 이 저장소 규칙에 맞춰 옮겼다 — 경로 `/api/stt`, 인증 `deps.current_user`,
스키마 `schemas/stt.py`, 전사 로직 `services/stt.py`. 요청 계약은 `frontend/API_REQUESTS.md` 6절.

| 메서드 · 경로 | 하는 일 | 응답 |
|---|---|---|
| `POST /api/stt/transcribe` | multipart `audio`(webm·mp4·wav·ogg·m4a, 5MB 이하)를 OpenAI `gpt-transcribe` 로 **계정 언어로** 전사. **저장하지 않는다** — 화면이 조치 메모 칸에 받아 적고 저장은 기존 조치 API | 200 `{text, model, language}` / 400 빈 파일 / 413 초과 / 415 형식 / 502 OpenAI 실패 / 503 키 없음 |

| 변수 | 기본값 | 뜻 |
|---|---|---|
| `OPENAI_API_KEY` | 없음 = 503 | 없으면 화면이 브라우저 내장 음성 인식으로 대신한다. 저장소에 넣지 않는다 |
| `STT_MODEL` | `gpt-transcribe` | 전사 모델 (10-30 변경) |

- **계정 언어로 듣는다** (10-26) — `app_user.language` 를 OpenAI 에 넘긴다. 응답에 `language` 가 추가됐다.
- **모델을 `gpt-transcribe` 로 바꿨다** (10-30) — 이전 `gpt-4o-mini-transcribe` 는 언어를 지정해도 무시해 태국어 계정 녹음이 태국어로 안 나왔다(10-29 무선 마이크 실험 0/12 → gpt-transcribe 12/12). gpt-4o 계열·whisper-1 은 2027-02-26 종료 예정. gpt-transcribe 는 언어를 `languages[]`, 힌트를 `keywords[]` 로 받아 `services/stt.py` 가 모델에 맞춰 이름을 바꿔 보낸다. 소음 제거는 쓰지 않는다(10-29 실험의 가장 나은 조합 기준).
- 용어 힌트는 언어별(`services/stt.py` `TERM_HINTS`) — **인도네시아어 12개·태국어 13개 초안**(10-29), 작업자 확인 전이라 확정 아님. 한국어 등 나머지 언어는 힌트 없음. 다른 언어 힌트를 붙이면 그 언어로 번역해 적는 일이 생겨(10-22 실측) 계정 언어 것만 쓴다.
- 힌트를 넣으면, 말소리가 없을 때 모델이 힌트를 그대로 받아 적는 것(10-16 실측)을 빈 문자열로 바꿔 돌려준다.
- 의존성: `httpx`(이미 있음) + `python-multipart`(업로드 파싱, 10-21 추가). `pip install -r requirements.txt` 다시 한 번.
- `tests/test_stt.py` — OpenAI 는 부르지 않고 `httpx.post` 를 가짜로 바꿔 검사한다.

**화면 연결 메모** (10-30, 프론트 작업용 — 백엔드는 이대로 준비됨):

- 녹음 버튼을 **조치 메모**와 **판정 변경 사유** 두 칸에 각각 둔다. 두 칸 모두 같은 `POST /api/stt/transcribe` 를 부르고, 응답 `text` 를 그 칸에 넣는다.
- **다시 녹음하면 칸을 비우고 새 결과로 바꿔 쓴다** (뒤에 덧붙이지 않음). 결과가 틀리면 작업자가 다시 녹음하거나 손으로 고친다.
- 녹음기는 한 번에 한 칸만 쓴다 — 한 칸을 녹음하는 동안 다른 칸 버튼은 막는다.
- 언어는 화면이 보내지 않는다. 서버가 로그인 계정 언어를 쓴다. 브라우저 녹음(webm)·아이폰(mp4)·삼성 녹음 앱(m4a) 모두 그대로 보내면 된다.
- 503(키 없음)이면 지금처럼 브라우저 내장 인식이나 손 입력으로 넘어간다.

### 메모 다국어 — 원어 그대로 저장, 다른 언어 화면에서 볼 때만 번역 (10-26 도입 · 11-02 개편)

작업자가 모국어로 남긴 조치 메모를 관리자·다음 교대 작업자가 **각자 계정 언어로** 본다. **프론트는 바꿀 것이 없다** —
지금처럼 `POST /api/inspections/{id}/actions` 로 `[판정:결함] 메모` 를 보내고, 판정 조회의 `actions[].content` 를 그대로 읽으면 된다.

**11-02 개편(사용자 결정)**: 영어를 거치지 않고 **쓴 언어 그대로 저장**하고, 다른 언어 계정이 **볼 때만** 그 언어로 번역한다.
미리 번역하지 않는다. 종전(10-26)에는 저장 때 영어 번역 + 나머지 5개 언어 미리 번역으로 메모 1건에 OpenAI 호출이
최대 12번이었다(메모 + 변경 사유 × 6개 언어). 지금은 저장 0번, 다른 언어로 처음 볼 때 조각 수만큼(메모 1~2번).

```
녹음 → POST /api/stt/transcribe          → {text, language}    계정 언어로 받아쓰기 (작업자가 확인·수정)
저장 → POST /api/inspections/{id}/actions {content}            영어로 번역해 저장 (번역 실패면 저장 안 함 502/503)
보기 → GET /api/inspections[/{id}]        → actions[].content   보는 사람 언어로 그때 번역 (한 번 만든 번역은 재사용)
```

| 무엇 | 내용 |
|---|---|
| 계정 언어 | `app_user.language` (`ko`·`en`·`id`·`th`, 기본 `ko`). 로그인·`/api/auth/me`·`/api/users` 응답에 `language`. 근무자 관리의 계정 발급(`POST /api/users`)·수정(`PATCH /api/users/{id}`)에서 `language` 로 정한다 |
| 요청마다의 화면 언어 (11-23) | 헤더 `X-UI-Language: en` 처럼 화면이 지금 쓰는 언어를 보내면 **그 요청은 그 언어로** 답한다(메모 번역 · 음성 받아쓰기 · 보고서 초안 · 새 메모의 원문 언어). 그 계정이 고를 수 있는 언어(`allowed_languages`, 관리자는 4종)일 때만이고, 아니거나 없으면 계정 언어 그대로다. 읽기 전용 접속은 헤더와 무관하게 한국어. 계정 하나를 여러 사람이 쓰면 한 사람이 계정 언어를 바꿀 때 다른 사람 화면의 메모 언어까지 바뀌던 것을 막는 용도다 — 화면이 헤더를 보내기 전까지는 달라지는 것이 없다 |
| 저장 | `action_record.content` 는 **영어**(11-16 팀 회의), `content_language='en'`, `source_language` 에 작업자 언어. 영어로 못 바꾸면 저장하지 않는다 — OpenAI 오류 502, 키 없음 503 (화면에 쓴 글이 남아 다시 누르면 된다) |
| 표시 | `actions[].content` = 보는 사람 언어(영어 계정이면 저장된 영어 그대로), `content_language` = 그 언어(번역 실패·키 없음이면 저장된 언어, 언어 모르는 기록은 `null`), `source_language` = 작업자 언어 |
| 표시 문자열 | `[판정:…]`·`[변경 사유]`·`(메모 없음)` 은 **번역하지 않는다** — 화면의 `parseContent` 가 그대로 동작한다 |
| 번역 저장 | `action_record_translation(action_id, language, content)` — 다른 언어로 처음 볼 때 만들고 다시 쓴다. 번역 모델을 바꾸면 이 테이블만 비운다 |
| 번역 실패 | 저장하지 않고 원문으로 답한다. 실패한 (조치, 언어)는 10분 동안 다시 번역하지 않는다(`memo_translation.RETRY_AFTER_SEC`, 11-23) — 번역 서버가 죽어 있을 때 조회마다 기다리지 않게. 프로세스마다 따로 기억한다 |
| 작업자 본인 | 저장된 영어를 계정 언어로 다시 번역한 문장이 보인다 (영어 계정이면 영어 그대로) |
| 영어가 아닌 기록 | 11-02~11-16 에 쓴 언어 그대로 저장된 기록은 `content_language` 그 언어에서 바로 번역한다. 11-02 이전 영어 기록은 따라잡기 SQL 로 `content_language='en'` 을 채운다 (안 채우면 `null` = 원문 그대로) |

| 변수 | 기본값 | 뜻 |
|---|---|---|
| `TRANSLATE_MODEL` | `gpt-4o-mini` | 번역 모델. **임시** — 마이크 실험 뒤 확정 (10-22). 키는 STT 와 같은 `OPENAI_API_KEY` |

- 코드: `services/languages.py`(언어 목록) · `services/translate.py`(OpenAI 채팅 API, httpx) · `services/memo_translation.py`(표시 문자열 보존·조회 시 번역·번역 저장)
- 번역 지시문(`translate._instruction`, 11-16): **용접 현장 글이라는 것**(`DOMAIN`) + **글 종류**(`KINDS` — 메모·공지·현장 지식, 호출하는 쪽이 `kind` 로 고른다) + **더하거나 빼거나 누그러뜨리지 말고 부정어·숫자·공정 번호를 지킬 것**(10-22 실험에서 "크지 않다"를 "커서"로 뒤집은 일) + **용어집**(`GLOSSARY`, ko·en·id·th). 영어 한 단어만 보고 옮기면 뜻이 갈린다 — 예: grind → 음식을 갈다
- 용어집의 id·th 는 STT 용어 힌트(10-29 마이크 실험 초안, 작업자 확인 전)에서 옮겼다. 빈칸은 정한 말이 없는 것 — 그 언어 쪽 줄은 지시문에 안 넣는다. 헷갈린 단어를 하나씩 못 박는 줄은 넣지 않는다 — 같은 오역이 여러 번 나오면 그때 추가
- 지시문·용어집·모델을 바꾸면 `action_record_translation` 을 비워야 새 지시문으로 다시 번역된다
- 시연 데이터(`make_demo_inspections.py`)의 한국어 조치는 `content_language` 가 비어 있어 번역 없이 그대로 보인다
- 보고서 5종(`report_sections.py`)의 "최근 조치"는 **만드는 관리자 계정 언어**로 번역해 넣는다 (10-26, `memo_translation.localize`). 번역 실패 시 원문 그대로
- 테스트: `tests/test_memo_translation.py`. conftest 의 `_fake_translate` 가 OpenAI 대신 `대상언어:원문` 을 돌려준다
- **옛 용어집 번역 다시 만들기 (11-23)**: 11-19 전에 저장한 현장 지식·공지 번역에는 「Yongrak」 같은 음역이 남아 있다(용어집 인도네시아어·태국어 칸이 비어 있었다). 원문에 용락·과볼록이 든 한국어 글만 골라 다시 번역한다. 실패한 칸은 옛 번역을 둔다. 조치 메모 번역은 건드리지 않는다

```bash
# Git Bash · backend/
python scripts/retranslate_glossary.py            # 대상만 센다
python scripts/retranslate_glossary.py --apply    # 다시 번역해 저장 (OpenAI 호출)
```

- **담을 수 없는 값 (11-23)**: bigint 를 넘는 숫자 · NUL 문자가 든 글 · 칸보다 긴 글 · 달력 끝 날짜(0001-01-01 · 9999-12-31)는 어느 API 든 422 다(`main.py` 예외 처리 — DB `DataError` · `OverflowError`). 전에는 500 이었다

### 인증 — `/api/auth` (FR-20 · NFR-12)

| 메서드 · 경로 | 하는 일 | 응답 |
|---|---|---|
| `POST /api/auth/login` | 사번·비밀번호 확인 → `user_session` 행 + **HttpOnly 쿠키** `wd_session` | 200 사용자 / 401 |
| `POST /api/auth/logout` | 세션 `revoked_at` 기록 + 쿠키 삭제. 세션이 없어도 성공 | 204 |
| `GET /api/auth/me` | 쿠키의 세션이 살아 있으면 사용자 | 200 / 401 |
| `GET /api/auth/view/<키>` | 읽기 전용 접속 링크 (11-17) — 비밀번호 없이 읽기 전용 세션 쿠키를 주고 첫 화면으로 | 303 `/` / 404 |

- 로그인 실패는 사번이 없든 비밀번호가 틀리든 **같은 401·같은 문구**다. 계정 존재 여부를
  응답으로 알 수 없게 한다.
- 세션에는 **로그인 시점의 `process_ids`** 를 싣는다 (설계서 3.11). 근무 중 담당이
  바뀌어도 그 세션에는 반영되지 않는다. `/me` 가 돌려주는 `process_ids` 가 그 값이다.
- 만료·폐기·위조 세션은 전부 같은 401 이다.
- 쿠키는 `HttpOnly` · `SameSite=Lax`. 로컬 HTTP 라 `Secure` 는 기본 꺼져 있다.
  프론트와 같은 오리진에서 쓰거나, 개발 중엔 Vite 프록시로 `/api` 를 넘긴다.

#### 읽기 전용 접속 링크 (11-17, 발표용 QR)

`GET /api/auth/view/<키>` 로 들어오면 비밀번호 없이 **읽기 전용 세션**을 받고 첫 화면(`/`)으로 넘어간다.
발표 때 청중이 QR 로 들어와 화면을 보되 아무것도 바꾸지 못하게 하려는 것이다 (11-13 보조강사님 피드백).

- **켜는 법**: `.env` 에 `VIEW_LINK_KEY`(추측할 수 없는 값 — `python -c "import secrets; print(secrets.token_urlsafe(16))"`)와
  `VIEW_LINK_LOGIN_ID`(보여 줄 계정의 사번)를 넣고 재시작한다. 하나라도 비면 꺼져 있고 주소는 404 다. 키가 틀려도 404.
  키는 깃·문서에 적지 않는다 (BR-04).
- **보이는 것**은 그 계정과 같다(관리자 사번이면 관리자 화면). 세션은 `user_session.read_only = true`, 만료는 일반 세션과 같다(`SESSION_TTL_HOURS`).
- **바꾸는 요청(POST·PUT·PATCH·DELETE)은 전부 403** `읽기 전용 접속입니다. 내용을 바꿀 수 없습니다`. 막는 곳은 `api/deps.py` 의
  `current_user` 하나다 — 로그인한 사람을 쓰는 API 가 전부 거친다. 로그아웃과 사번 로그인은 된다(세션 없이 받는 요청).
  조회(GET)는 평소대로라, 조회가 만드는 기록(메모 번역 캐시 등)은 생긴다.
- **응답**: 로그인·`/me` 에 `read_only` — 화면이 버튼을 숨길 때 쓴다(숨기지 않아도 서버가 막는다). 읽기 전용 세션은 `demo_enabled` 가 항상 false 다.
- **주의**: 링크를 연 브라우저는 그 전 로그인 쿠키가 읽기 전용 세션으로 바뀐다 — 발표자 PC 에서는 열지 않는다.
  끄려면 `VIEW_LINK_KEY` 를 비우고 재시작한다. 이미 만든 세션까지 끊으려면 `UPDATE user_session SET revoked_at = now() WHERE read_only;`
- 테스트: `tests/test_view_link.py` — 쓰기 API 전부(OpenAPI 문서 기준)를 읽기 전용 세션으로 불러 403 을 확인한다. 새 쓰기 API 가 `current_user` 를 안 거치면 여기서 걸린다.

환경 변수:

| 변수 | 기본값 | 뜻 |
|---|---|---|
| `SESSION_TTL_HOURS` | `8` | 세션 만료 시간. 확정값은 미정이라 열어 뒀다 |
| `COOKIE_SECURE` | `0` | `1` 이면 HTTPS 에서만 쿠키를 보낸다 |

이미 만든 DB 에 `user_session.process_ids` 가 없으면 아래 "이미 만든 DB 를 최신
스키마로 따라잡기"를 본다.

접속 문자열 기본값은 `fp:fp@127.0.0.1:5432/fp`다. 바꾸려면 저장소 루트(또는 `backend/`) `.env`에
`DATABASE_URL`을 넣는다.

**`localhost` 대신 `127.0.0.1`을 쓴다.** 이유는 아래 "알려진 문제"에 있다.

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

파일은 `{"splits": {"train": [...], "val": [...], "test": [...]}}` 형태이고
목록이 배치 ID(`DIRECTORY`)다. 최상위에 바로 `train`/`val`/`test` 를 둔
형태도 받는다. `by` 가 `DIRECTORY` 가 아니면 BR-02 위반이라 중단한다.

**적재 후 배치 교집합을 직접 센다.** 한 배치가 여러 분할에 걸쳐 있으면
그대로 출력한다. 안 넘기면 원본 `SPLIT`이 들어가는데, 그건 비지도용이라
236개 중 216개가 걸친다.

## Docker가 안 되는 환경 — WSL로 대체

계정 경로에 한글이 있으면 Docker Desktop이 뜨지 않는다(아래 "알려진 문제").
그때는 WSL에 PostgreSQL을 직접 올린다. **2026-09-21에 이 경로로 검증했다.**

```powershell
wsl --install -d Ubuntu --no-launch
wsl -d Ubuntu -u root -- apt-get update
wsl -d Ubuntu -u root -- apt-get install -y postgresql postgresql-18-pgvector
```

배포판 안에서 (`wsl -d Ubuntu -u root`):

```bash
CONF=/etc/postgresql/18/main
sed -i "s/^#\?listen_addresses.*/listen_addresses = '*'/" $CONF/postgresql.conf
echo "host all all 0.0.0.0/0 scram-sha-256" >> $CONF/pg_hba.conf

# systemd 를 켜면 postgresql 이 배포판 부팅 때 자동으로 뜬다
printf '[boot]\nsystemd=true\n' > /etc/wsl.conf

su - postgres -c "psql -c \"CREATE ROLE fp LOGIN PASSWORD 'fp'\""
su - postgres -c "createdb -O fp fp"
su - postgres -c "psql -d fp -c 'CREATE EXTENSION vector'"
```

`%USERPROFILE%\.wslconfig` 에:

```ini
[wsl2]
networkingMode=mirrored
vmIdleTimeout=2147483647
```

설정을 바꾼 뒤 `wsl --shutdown` 으로 한 번 내렸다 올린다.

## 시연용 판정 데이터

화면과 질의를 붙여 보려면 `inspection` 계열에 데이터가 있어야 한다. 모델이
아직 안 붙었으므로 임시로 만들어 둘 수 있다.

```bash
python scripts/make_demo_inspections.py --limit 800
python scripts/make_demo_inspections.py --clear      # 지울 때
```

> **이것은 모델 추론 결과가 아니다.** `manifest.csv`의 정답 라벨에서 그럴듯한
> 확률을 역으로 지어낸 것이다. **성능 수치의 근거로 쓰면 안 된다** (BR-13).
> 모델이 붙으면 `--clear` 로 지우고 진짜 추론 결과로 바꾼다.

만든 행은 `inspection.env_note = 'DEMO_GENERATED'` 로 표시해 두어 `--clear` 가
정확히 그것만 지운다. 시드와 `weld_sample` 적재분은 건드리지 않는다.

시드를 고정했으므로(BR-09) 같은 `--limit` 이면 같은 데이터가 나온다.

### 이미 만든 DB 를 최신 스키마로 따라잡기

11-27 동일 결함 **연속** 자동 호출로 전환할 때는 판정을 생성하는 서비스를 멈춘 뒤 아래 순서로 적용한다.

1. 기존 DB에 자동 호출 컬럼을 추가한 적이 없다면 [`scripts/migrate_repeat_calls.sql`](scripts/migrate_repeat_calls.sql)을 먼저 적용한다.
2. 새 버전의 `backend` 디렉터리에서 [`python scripts/migrate_consecutive_calls.py`](scripts/migrate_consecutive_calls.py)를 실행한다. 기존 검사에서 한국 시간 당일의 유효 판정 순서를 복원한다. 이 단계에서는 관리자 호출을 보내지 않는다.
3. 새 서버를 시작한다. 공정·비드별로 서로 다른 제품에서 같은 결함이 연속 검출되면 5·10·15번째마다 호출한다. 정상 또는 해당 결함이 없는 유효 판정은 그 결함의 횟수를 끊는다. 판단 보류와 사진 누락은 건너뛰고 직전 횟수를 유지한다.

`create_all()`은 **없는 테이블만 만든다.** 이미 있는 테이블의 컬럼·제약은 손대지
않으므로, `models.py`가 바뀌어도 돌아가는 DB에는 안 반영된다. `smoke_test.py`가
"들어가 버렸다"로 잡아낸다.

**09-22 이전에 DB 를 만든 사람은 아래 중 하나를 한다.** 가장 쉬운 건 다시 만드는 것이다.

```bash
python scripts/seed.py --reset                      # 스키마를 다시 만든다 (적재·시연 데이터 날아감)
python scripts/load_intel.py --root "$WELD_DATA_ROOT"
python scripts/make_demo_inspections.py --limit 800
python scripts/smoke_test.py
```

적재분을 지키고 싶으면 아래 SQL 을 **위에서부터 순서대로** 실행한다. 이미 적용된 줄은
`IF NOT EXISTS`·`IF EXISTS` 덕에 그냥 넘어간다. 시연 판정은 마지막에 다시 만든다.

```sql
-- 09-22 · 재검사 결과 코드 4값 (설계서 4장)
ALTER TABLE action_record DROP CONSTRAINT IF EXISTS ck_action_result_status;
ALTER TABLE action_record ADD CONSTRAINT ck_action_result_status
  CHECK (result_status IS NULL OR result_status IN
         ('NORMAL','PARTIAL_IMPROVED','SAME','OTHER_DEFECT'));

-- 09-28 · 변형(Warping) 제거, 결함 코드 C01~C09 (설계서 v1.4)
--   옛 C09=Warping 행은 지우고, 옛 C10=Crater_Cracks 는 C09 로 당긴다.
--   C10 이 남아 있을 때만 실행된다 — 이미 당긴 DB 에서 다시 돌려도 크레이터 균열이 지워지지 않는다.
--   10-30 부터 C10 은 작업 누락(아래 10-30 SQL)이라, 새 코드(C11)가 한 행이라도 있으면 이 블록은 건너뛴다
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM inspection_defect WHERE defect_code = 'C10')
     AND NOT EXISTS (SELECT 1 FROM inspection_defect WHERE defect_code = 'C11') THEN
    DELETE FROM inspection_defect WHERE defect_code = 'C09';
    UPDATE inspection_defect SET defect_code = 'C09' WHERE defect_code = 'C10';
    UPDATE knowhow SET defect_codes = array_replace(array_remove(defect_codes, 'C09'), 'C10', 'C09');
  END IF;
END $$;
ALTER TABLE inspection_defect DROP CONSTRAINT IF EXISTS ck_inspection_defect_code;
ALTER TABLE inspection_defect ADD CONSTRAINT ck_inspection_defect_code
  CHECK (defect_code IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09'));

-- 09-28 · 세션에 로그인 시점 담당 공정을 싣는다 (설계서 v1.5)
ALTER TABLE user_session ADD COLUMN IF NOT EXISTS process_ids BIGINT[];

-- 09-29 · 판정 단위 사진 1장 (설계서 v1.6). 옛 판정은 NULL 로 남는다 (5장 평균 시절 값)
ALTER TABLE inspection ADD COLUMN IF NOT EXISTS image_no SMALLINT;

-- 10-13 · 관리자 호출 처리 완료 (설계서 v1.7). 확인(seen_at) 뒤에만 API 가 채운다
ALTER TABLE supervisor_call ADD COLUMN IF NOT EXISTS completed_by BIGINT REFERENCES app_user(user_id);
ALTER TABLE supervisor_call ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ;

-- 10-21 · 보고서 5종(설계서 v1.8) — 라인·공정 범위, 종류별 입력값, 구역별 초안. 근무 예정(shift)은 새 테이블이라 create_all() 이 만든다
ALTER TABLE report ADD COLUMN IF NOT EXISTS process_id BIGINT REFERENCES process(process_id);
ALTER TABLE report ADD COLUMN IF NOT EXISTS params JSONB;
ALTER TABLE report ADD COLUMN IF NOT EXISTS sections JSONB;
ALTER TABLE report DROP CONSTRAINT IF EXISTS ck_report_type;
ALTER TABLE report ADD CONSTRAINT ck_report_type
  CHECK (report_type IN ('QUALITY','HANDOVER','PERFORMANCE','CHANGE','NONCONFORMANCE','NOTICE'));

-- 10-26 · 메모 다국어 (설계서 v1.9) — 계정 언어, 조치 작성 언어. 조치 번역(action_record_translation)은 새 테이블이라 create_all() 이 만든다
ALTER TABLE app_user ADD COLUMN IF NOT EXISTS language VARCHAR(5) NOT NULL DEFAULT 'ko';
ALTER TABLE action_record ADD COLUMN IF NOT EXISTS source_language VARCHAR(5);

-- 11-02 · 메모 번역 흐름 개편 (설계서 v1.14) — 원어 그대로 저장. 그 전 기록은 영어라 content_language='en' 으로 표시한다
ALTER TABLE action_record ADD COLUMN IF NOT EXISTS content_language VARCHAR(5);
UPDATE action_record SET content_language = 'en' WHERE source_language IS NOT NULL AND content_language IS NULL;

-- 11-16 · 메모 영어 저장 (설계서 v1.19) — 스키마 변경 없음. 새 기록부터 content = 영어, content_language = 'en'.
-- 지시문이 바뀌었으니 조치 번역을 비운다 (다음에 볼 때 새 지시문으로 다시 번역)
DELETE FROM action_record_translation;

-- 11-16 · 지원 언어 4종(ko·en·id·th) 밖 값 정리 — 기존 DB 만. 새 DB 는 seed.py 가 4종만 넣는다
UPDATE app_user SET allowed_languages = ARRAY(
    SELECT l FROM unnest(allowed_languages) AS l WHERE l IN ('ko','en','id','th'));
UPDATE app_user SET allowed_languages = array_prepend('ko', allowed_languages)
  WHERE NOT ('ko' = ANY(allowed_languages));
UPDATE app_user SET language = 'ko' WHERE language NOT IN ('ko','en','id','th');
UPDATE app_user SET language = 'th', allowed_languages = '{th,ko,en}' WHERE login_id = '20240004';  -- 시드 계정 (seed.py 와 같게)
UPDATE action_record SET content_language = NULL WHERE content_language NOT IN ('ko','en','id','th');
UPDATE notice SET translations = COALESCE((SELECT jsonb_object_agg(k, v) FROM jsonb_each(translations) AS t(k, v)
    WHERE k IN ('ko','en','id','th')), '{}'::jsonb);
UPDATE knowhow SET translations = COALESCE((SELECT jsonb_object_agg(k, v) FROM jsonb_each(translations) AS t(k, v)
    WHERE k IN ('ko','en','id','th')), '{}'::jsonb);

-- 11-17 · 읽기 전용 접속 링크 (설계서 v1.21) — 세션에 읽기 전용 표시. 기존 세션은 전부 false
ALTER TABLE user_session ADD COLUMN IF NOT EXISTS read_only BOOLEAN NOT NULL DEFAULT false;

-- 10-28 · 작업자 허용 언어 (API_REQUESTS.md 10절). 전체 공지(notice)는 새 테이블이라 create_all() 이 만든다
ALTER TABLE app_user ADD COLUMN IF NOT EXISTS allowed_languages VARCHAR(5)[] NOT NULL DEFAULT '{ko}';
UPDATE app_user SET allowed_languages = array_append(allowed_languages, language)
  WHERE NOT (language = ANY(allowed_languages));

-- 10-29 · 현장 지식 번역 (API_REQUESTS.md 12절, 설계서 v1.11) — 원문 언어, 언어별 번역. 옛 글은 'ko'·{} 로 원문만 보인다
ALTER TABLE knowhow ADD COLUMN IF NOT EXISTS source_language VARCHAR(5) NOT NULL DEFAULT 'ko';
ALTER TABLE knowhow ADD COLUMN IF NOT EXISTS translations JSONB NOT NULL DEFAULT '{}'::jsonb;

-- 09-29 · 시드 사번을 UI 프로토타입과 맞춘다 (W0001~M0001 → 8자리). 이미 바뀐 DB 에선 0행
UPDATE app_user SET login_id = CASE login_id
  WHEN 'W0001' THEN '20240001' WHEN 'W0002' THEN '20240002' WHEN 'W0003' THEN '20240003'
  WHEN 'W0004' THEN '20240004' WHEN 'M0001' THEN '20150031' ELSE login_id END
  WHERE login_id IN ('W0001','W0002','W0003','W0004','M0001');

-- 10-30 · 결함 코드 C10 작업 누락 · C11 편용접 (설계서 v1.12, 현장 모델 클래스). 옛 C10(크레이터 균열)과 다른 코드다
ALTER TABLE inspection_defect DROP CONSTRAINT IF EXISTS ck_inspection_defect_code;
ALTER TABLE inspection_defect ADD CONSTRAINT ck_inspection_defect_code
  CHECK (defect_code IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09','C10','C11'));

-- 10-30 · 시드 계정 언어·관리자 이름을 프론트 시드(workerLanguages.ts · 로그인 안내)와 맞춘다. 새 DB 는 seed.py 가 넣는다
UPDATE app_user SET language = 'ko', allowed_languages = '{ko,en}'    WHERE login_id = '20240001';
UPDATE app_user SET language = 'id', allowed_languages = '{id,ko,en}' WHERE login_id = '20240002';
UPDATE app_user SET language = 'th', allowed_languages = '{th,ko,en}' WHERE login_id = '20240003';
UPDATE app_user SET name = '김관리' WHERE login_id = '20150031' AND name = '관리자';

-- 10-30 · 세트 판정(제품 1개 = 비드 사진 5장, API_REQUESTS.md 11절). 비드별 결과를 JSON 으로 둔다
ALTER TABLE inspection ADD COLUMN IF NOT EXISTS beads JSONB;

-- 11-06 · 현장 지식 사진 (설계서 v1.16, 소민 요청 A3). 새 테이블이라 create_all()(seed.py·load_*.py)로도 생긴다
CREATE TABLE IF NOT EXISTS knowhow_photo (
  photo_id     BIGSERIAL PRIMARY KEY,
  knowhow_id   BIGINT NOT NULL REFERENCES knowhow(knowhow_id) ON DELETE CASCADE,
  rel_path     VARCHAR(80) NOT NULL,
  content_type VARCHAR(20) NOT NULL,
  size_bytes   BIGINT NOT NULL,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_knowhow_photo_knowhow_id ON knowhow_photo (knowhow_id);

-- 11-11 · Drive 수신함 (설계서 v1.18). 새 테이블이라 create_all()(seed.py)로도 생긴다
CREATE TABLE IF NOT EXISTS drive_inbox_file (
  file_id       VARCHAR(128) PRIMARY KEY,
  name          VARCHAR(255) NOT NULL,
  side          VARCHAR(2) NOT NULL CONSTRAINT ck_drive_inbox_side CHECK (side IN ('RH','LH')),
  taken_at      TIMESTAMPTZ,
  status        VARCHAR(10) NOT NULL CONSTRAINT ck_drive_inbox_status CHECK (status IN ('DONE','HOLD','ERROR')),
  note          TEXT,
  sample_id     VARCHAR(128),
  inspection_id BIGINT,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 11-10 · 공정 RH/LH 전환(설계서 v1.17)은 SQL 이 아니라 스크립트다 — 판정을 부품 side 로 재배정한다:
--   python scripts/migrate_rhlh.py   (위 「공정 RH / LH 전환」 절)

-- 11-27 · 공지 대상 공정 (노션 11/27 B안) — NULL = 전체, 배열 = 그 공정 담당자만
ALTER TABLE notice ADD COLUMN IF NOT EXISTS target_process_ids BIGINT[];
-- 11-27 · 공정별 결함 임계값 표 — scripts/migrate_thresholds_notice_targets.sql (위 ALTER 도 들어 있다)
```

```bash
# 시연 판정은 옛 코드로 만들어졌으니 다시 만든다
python scripts/make_demo_inspections.py --clear
python scripts/make_demo_inspections.py --limit 800
python scripts/smoke_test.py
```

**새 스키마 변경이 생기면 이 목록의 맨 아래에 SQL 을 추가한다.** 마이그레이션 도구를
안 쓰는 대신 이 목록이 그 역할을 한다.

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
stmt = scope_inspections(stmt, who)  # 조회
require_process(who, process_id)  # 쓰기 직전
```

`Principal`은 **로그인 시점에 확정**해 세션에 싣는다. 근무 중에 관리자가 담당을
바꿔도 그 세션에는 반영되지 않는다. 재로그인해야 한다 (설계서 3.10).

`scope_statistics` 는 11-10 부터 `scope_inspections` 와 같은 **공정 범위**다(라인 폐지 — 공정이 RH·LH 둘뿐).

## 검증 기록

2026-09-21, WSL2 Ubuntu 26.04 + PostgreSQL 18.6 + pgvector 0.8.1에서 확인했다.

| 항목 | 결과 |
|---|---|
| 스키마 생성 | 11테이블 |
| 시드 | 공정 6 · 사용자 5 |
| 적재 | **샘플 4,040행 / 배치 236개** (4.2초) |
| 분할 | 팀 파일 `v2_661717_s42.json` 적용. TRAIN 154배치/2,634 · VAL 41/709 · TEST 41/697 |
| BR-02 | **여러 분할에 걸친 배치 0개** |
| 이미지 총계 | **20,185장** — 5장짜리 4,037 + 0장 3개. 문서 기록과 일치 |
| `smoke_test.py` | **23항목 전부 통과** (09-28 재검증) |
| `tests/test_auth.py` | **9항목 전부 통과** (09-28) — 로그인 성공·실패 동일 응답·쿠키 HttpOnly·로그아웃 폐기·만료 거부·담당 스냅숏 |
| `tests/test_access_api.py` | **8항목 전부 통과** (09-28) — 타공정 작업자 403/404 · 관리자 200 · TASK 목록 범위 · 확인 전 완료 409 · 조치 저장 시 자동 확인 · 호출 접수 관리자 전용 · 노하우 코드 검증 |
| `tests/test_judgement.py` · `test_ml_bridge.py` | **16항목 전부 통과** (09-28) — 판정 규칙과 모델 배선, 가짜 모델 |
| `tests/test_stream.py` | **3항목 전부 통과** (09-28) — 작업자 403 · limit 만큼 판정 후 정지 · `since_id` 폴링 오래된 순 · 정지 |
| `tests/test_users.py` | **5항목 전부 통과** (09-28) — 작업자 403 · 공정 목록 · 해시 미노출 · 담당 편집과 없는 공정 422 · 살아 있는 세션 불변 |
| `tests/test_stats.py` | **5항목 전부 통과** (09-28) — 오늘 기본값 · 담당 공정 범위(RH 작업자만 잡힘, 11-10) · 기간 역전 422 · 상태/결함/기간 필터와 총건수 헤더 · 공정 필터는 담당 범위 안에서만 |

`smoke_test.py`가 확인하는 것 — 작업자가 담당 공정만 보는지, 관리자가 전부
보는지, 담당 없는 작업자가 아무것도 못 보는지, 담당 밖 쓰기가 막히는지,
**통계의 라인 범위와 상세의 공정 범위가 실제로 다른지**, CHECK 제약이 잘못된
코드값을 거부하는지, 판정 1건당 TASK가 1개인지, **확인해도 완료가 아닌지**,
확인된 TASK도 미처리 목록에 남는지, 복합 결함이 두 행으로 동시에 참이 되는지.

시험이 만든 데이터는 끝나면 스스로 지운다. 시드와 적재분은 건드리지 않는다.

### 실측으로 고친 것

`sample_id`가 설계서의 `VARCHAR(64)`를 넘었다. `manifest.csv`의 `SUBDIRS`가
**최대 78자**다. `sample_id`·`batch_id`를 128로 넓히고 설계서도 고쳤다.

## 알려진 문제

### Docker Desktop이 안 뜬다 — 계정 경로에 한글

```
remove ...\Docker\run\sailor-ingest.sock:
The file cannot be accessed by the system.
```

`C:\Users\<한글이름>` 처럼 **비ASCII 경로**에서 Docker가 AF_UNIX 소켓을 만들면
Error 1920이 나고 그 파일은 어떤 방법으로도 못 지운다. `Remove-Item`·`del`·
`rmdir`·`fsutil reparsepoint delete`·**재부팅** 전부 실패한다. 폴더를 통째로
이름 바꿔 비워도 **새로 만든 소켓이 즉시 같은 상태가 된다.**

Docker 설정으로 우회할 수 없다. WSL을 쓰거나 ASCII 계정을 새로 만들어야 한다.

### `localhost`로 붙으면 16초씩 걸린다

WSL2 미러 네트워킹에서 `::1`이 응답하지 않는다. psycopg가 IPv6를 먼저 시도하다
타임아웃을 먹는다. **`127.0.0.1`을 쓰면 0.02초다.**

### 배포판이 저절로 내려간다

WSL은 안에 프로세스가 없으면 배포판을 종료한다. systemd로 postgresql이 떠
있어도 마찬가지다. **Windows에서 127.0.0.1:5432로 붙는 것은 배포판을 깨우지
못한다** — `wsl.exe` 명령만 깨운다.

Windows 쪽에서 붙잡아 둔다. 로그인할 때마다 한 번 실행하면 된다.

```powershell
Start-Process wsl.exe -ArgumentList '-d','Ubuntu','-u','root','--exec','/bin/sleep','infinity' -WindowStyle Hidden
```

배포판 안에도 `wsl-keepalive.service`를 걸어 두었다.

### passlib은 쓰지 않는다

passlib 1.7.4가 bcrypt 5.x의 백엔드 탐지에서 깨진다
(`password cannot be longer than 72 bytes`). `bcrypt`를 직접 쓴다.
