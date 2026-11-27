# 현장 비드 분류 — 시연 채택 가중치 사용 계약 (2026-10-30 팀장 확정)

**채택본: `field_cls_v2345_11n_800str_s2026_1030.pt`**
(= 파드 `/data/field_cls/runs_cls/v2345_11n_800str_s2026/weights/last.pt` · 3,204,283 B ·
SHA256 `615ECBF1376C8B292D43830BF593BDCBFA363ECCD5C8ADFE6589BFED6781BE8B`)

yolo11n-cls · 학습 v2345(2~5차 수집 3,464장 · 8클래스) · 입력 800² str(왜곡 리사이즈) · 30에폭 · 시드 2026 ·
ultralytics 8.4.138 기본 하이퍼파라미터(optimizer auto → AdamW). 근거: 보고서 ⑩
`ml/reports/field-cls/v2345_baseline_e60_1030.md`(노션 10/30) — 시드 3 중 argmax 정확도·과검·크랙 F1 최고.
에폭 60 가중치는 전 작동점 열세라 제외.

## LLM·백엔드 연동 메모 (이 폴더를 에이전트에게 넘길 때 먼저 읽힐 것)

1. **이 묶음은 분류 모델이다**(yolo11n-cls · 8클래스). 모델이 받는 입력은 "정사각 800×800 으로 왜곡된 4:3 비드 크롭" 하나뿐이다.
   원본 사진이나 임의 크기 이미지를 `YOLO(pt).predict()` 에 직접 넣으면 ultralytics 기본 CenterCrop 이 걸려 **다른 모델이 된다**
   — 백엔드 `ml_bridge.py` 류에서 `MODEL_WEIGHTS` 만 올려 바로 predict 하지 말 것.
2. **진입점은 `infer_field_demo.py` 의 함수들이다.** `import infer_field_demo as D` 뒤
   `D.load_photo(path)` → `D.select_bead_box(bb_model, im, device)` → `D.derive_crop_n(box, *im.size)` → `D.crop_image(im, crop_n)`
   → `D.classify(cls_model, crop_im, device, k=None)`. 모델 객체(`YOLO(...)`)는 프로세스당 한 번만 만들어 재사용한다(장당 CPU 약 0.46 s, 로드 포함 단발 실행은 6 s).
3. **`classify()` 반환값**: `judgement`(정상/결함) · `class`(영문) · `label`(한글) · `defect_score`(= 1−P(good), 0~1) · `argmax_class` · `probs`(8클래스, 합 1) · `rule`.
   `k=None` 이면 argmax 판정, `k` 를 주면 결함 점수 ≥ k 를 결함으로 본다. 5장 세트 평균·보류(HOLD)·임계값 같은 운용 규칙은 이 묶음 밖(백엔드 judgement)에서 정한다.
4. **클래스 8종(모델 내장 순서)**: burnthrough 용락 · crack 크레이터 크랙 · good 정상 · missing 작업 누락 · offweld 편용접 · overconvex 과볼록 · overlap 오버랩 · porosity 기공.
   오버랩은 5차 수집부터 생긴 신규 결함 — 화면·DB 의 결함 종류 목록에 없으면 추가가 필요하다.
5. **바운딩 박스(BB) 모델은 별도 zip**(`v4_s480_e30_seed2026_last.pt`, 10/25 채택본). 스크립트와 같은 폴더에 두면 `--bb` 없이 잡히고, 규칙(imgsz 480 · conf 0.01 · 중앙 우선 1개)은 스크립트에 그대로 들어 있다.
   박스를 다른 데서 받으면 `--crop x y w h`(0~1 비율), 이미 크롭된 이미지면 `--cropped`.
6. **고정값(바꾸지 말 것)**: 입력 800 · BILINEAR 리사이즈 · α 1.047 · β −0.02 · EXIF 회전 반영 · last.pt. 무결성은 `SHA256SUMS` 로 확인한다.
7. 성능 수치는 아래 표가 전부이며 **대외 주장 금지**(시연 시나리오 "말하지 않는 것"). 질문·수정 요청은 김대호에게.

## 묶음 구성

| 파일 | 용도 |
|---|---|
| `field_cls_v2345_11n_800str_s2026_1030.pt` | 분류 가중치(채택본) |
| `infer_field_demo.py` | 추론 예시 — 원본 사진 → 바운딩 박스 → 4:3 크롭 → 800² 왜곡 → 분류. 분류 모델의 입력을 만드는 체인 |
| `README.md` · `SHA256SUMS` | 이 문서 · 파일 해시 |
| (별도 zip · 선택) 바운딩 박스 모델 | **이 묶음의 본체는 분류 모델이다.** 크롭 박스를 만드는 바운딩 박스(BB) 검출 모델은 10/25 채택본(`v4_s480_e30_seed2026_last.pt`, yolo11s·480)을 그대로 쓰며, 팀장 요청으로 노션 10/30 같은 토글에 `bbox_v4_s480_e30_seed2026_1030.zip`(18.3MB, 그 README 동봉)으로 함께 올려 두었다(사용 여부는 팀장 검토 중). 박스가 있으면 `--crop`, 이미 크롭된 이미지면 `--cropped`, 검출 모델을 쓰면 `--bb <경로>` |

깃 저장소(`ml/field_cls/release/demo_1030/`)에는 스크립트·README·해시만 있다(`*.pt` 는 .gitignore). 가중치는 노션
10/30 아카이빙 페이지의 zip 으로 받는다.

## 추론 규칙 (이대로만 쓸 것 — 어기면 다른 모델이 된다)

`.pt` 에는 전처리가 남지 않는다. 학습 때 모델이 본 입력은 아래 체인의 결과이며, 정사각이 아닌 이미지를 바로
`predict` 에 넣으면 ultralytics 기본 CenterCrop 이 양옆을 잘라 Intel 라인 실측 기준 71.7% 가 뒤집힌다.

```
원본 사진 ─EXIF 회전 반영(ImageOps.exif_transpose)·RGB─▶ 바운딩 박스(BB) 1개: 팀 보유 10/25 채택 검출 모델(imgsz 480 · conf 0.01 · 중앙 우선) 또는 사람이 그린 박스
  ─▶ 크롭 박스 = 박스 폭 ×1.047 · 4:3 · 세로 오프셋 −0.02bh (prefill_boxes.derive_crop_n)
  ─▶ 원본 해상도에서 round(비율×크기) 로 크롭 ─▶ 800×800 BILINEAR 왜곡 리사이즈 ─▶ predict(imgsz=800)
  ─▶ 8클래스 확률 → argmax(기본) 또는 결함 점수 = 1−P(good) ≥ k
```

```python
from ultralytics import YOLO
from PIL import Image, ImageOps
import infer_field_demo as D                     # 묶음의 스크립트를 그대로 import

bb, cls = YOLO("v4_s480_e30_seed2026_last.pt"), YOLO(D.CLS_WEIGHTS)   # 바운딩 박스 가중치는 팀 보유본 경로(--bb)
im = D.load_photo("사진.jpg")                    # EXIF 회전 반영 RGB
box, conf = D.select_bead_box(bb, im, "cpu")     # 바운딩 박스 1개(정규화 xyxy). 없으면 (None, None) → 사람이 그린다
crop_n = D.derive_crop_n(box, *im.size)          # [x, y, w, h] 0~1
result = D.classify(cls, D.crop_image(im, crop_n), "cpu")   # k=None → argmax, k=0.7 → 임계값 운용
```

- 입력 크기 **800 고정**(`imgsz` 를 바꾸면 안 된다). 리사이즈는 **BILINEAR**(학습 사본 생성기와 동일).
- 이미 4:3 크롭된 이미지(dataset_vN 규격)는 `--cropped`, 사람이 그린 박스는 `--crop x y w h` 로 준다.
- 클래스 순서(모델 내장) `0 burnthrough · 1 crack · 2 good · 3 missing · 4 offweld · 5 overconvex · 6 overlap · 7 porosity`.
  한글: 용락 · 크레이터 크랙 · 정상 · 작업 누락 · 편용접 · 과볼록 · 오버랩 · 기공.
- **argmax** = 8개 확률 중 최댓값 클래스. 임계값 운용은 결함 점수 ≥ k 면 결함, 종류는 결함 클래스 중 1등. k 는 팀이 정한다.

## 성능 (val 610 = 정상 434 · 결함 176 · 라벨러 크롭 · 하네스 측정 · 시험셋 미개봉)

| 지표 | s2026(채택) | 시드 3 평균 ± σ |
|---|---|---|
| 정확도(8클래스 argmax) | **0.8213** | 0.8175 ± 0.003 |
| 미검(결함→정상) / 과검(정상→결함) | **63 / 11** | 63.0 ± 0.8 / 12.3 ± 0.9 |
| macro F1(7) | 0.427 | 0.436 |
| 크랙(57) / 기공(49) / 오버랩(26) / 용락(24) / 과볼록(14) F1 | 0.366 / 0.606 / 0.906 / 0.143 / 0.111 | 0.286 / 0.593 / 0.918 / 0.235 / 0.116 |
| 부품(122 = 결함 101 · 정상 21, OR 규칙) 놓침 / 오검 | 19 / 7 | 20.3 / 6.7 |
| 임계값 스윕 미검/과검 k=0.5 · 0.7 · 0.8 · 0.9 | 61/12 · 72/8 · 76/4 · 90/2 | 60.3/13.3 · 71.3/8.3 · 76.3/5.3 · 89.7/2.3 |

같은 410장(옛 평가셋)만 보면 v234 모델 미검 62.7 → v2345 52.3. v5 val 200장은 미검 16% 로 쉬운 셋이라 610 합산
수치를 이전 보고서의 410 수치와 직접 비교하면 안 된다. **발표·영상에서 성능 수치를 주장하지 않는다**(시연
시나리오 "말하지 않는 것").

## 시연 체인(바운딩 박스 모델 크롭) 검증 — 10/30 로컬 CPU · v5 val 200장 원본 사진

val 수치는 라벨러가 그린 크롭 기준이고, 시연은 바운딩 박스 모델이 그린 박스에서 파생한 크롭을 쓴다. 두 경로를 같은 200장에서 대조했다.

| 항목 | 라벨러 크롭 | BB 크롭(시연 체인) |
|---|---|---|
| 미검 /66 · 과검 /134 | 9 · 6 | 10 · 6 |
| 8클래스 정확도 | 0.845 | 0.840 |
| BB 무검출 | — | 0 |

argmax 일치 192/200(96%) · 이항 판정 뒤집힘 7장 · 크롭 IoU 중앙값 0.970(최소 0.619) · |ΔP(good)| 중앙값 0.005.
**집계는 같지만 경계 사례는 크롭 몇 px 차이로도 뒤집힌다**(|ΔP(good)| ≥ 0.2 가 13장 — 예: dh5_0008 크랙이 라벨러
크롭 P(good) 0.23 → BB 크롭 0.67). 시연 영상에서 특정 사진의 판정이 라벨과 다를 수 있으니 촬영 전 리허설로
사진을 고른다. 로컬 CPU 와 파드 GPU·JPEG 재인코딩 차이로 P(good) 가 최대 0.016 다를 수 있다(6장 표본).

속도(i7-10750H CPU · torch 2.14 · ultralytics 8.4.154): 모델 로드 후 BB+분류 **약 0.46 s/장**(200장 92 s).
스크립트 1회 실행은 모델 로드 포함 약 6.5 s.

## 하지 말 것

- 정사각이 아닌 이미지를 `predict` 에 직접 넣기 · `imgsz` 변경 · 다른 리사이즈 필터 · EXIF 회전 생략.
- `best.pt` 사용(채택 규칙은 last.pt 고정 — fitness 에 top5 가 섞이는 결함) · 시험셋(test_v5 봉인) 평가.
- 성능 수치의 대외 주장 · 가중치의 팀 외부 공개·배포(팀장 승인 전).

## 재현

파드 런 `runs_cls/v2345_11n_800str_s2026/`(`queue_v2345_base.sh`, 10/29 15:18~17:24) · 데이터 `ds_v2345str` · 평가
`eval_field_cls.py --imgsz 800` · 저장소 `feature/ml-split`. 크롭 규칙 원본 `ml/field_dataset/prefill_boxes.py`,
왜곡 사본 원본 `ml/field_cls/make_stretch_copies.py`, 데이터셋 크롭 원본 `ml/field_dataset/rebuild_from_manifests.py`.
