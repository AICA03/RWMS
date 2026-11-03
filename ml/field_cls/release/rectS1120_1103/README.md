# 현장 비드 분류 — rectS 1120 가중치 사용 안내 (2026-11-03 팀장 지시로 팀 공유)

**가중치: `field_cls_v23456_11n_1120rectS_s2026_1103.pt`**
(= 파드 `/data/field_cls/runs_cls/v23456_11n_1120rectS_s2026/weights/last.pt` · 3,201,467 B ·
SHA256 `5C891A71ECE19D257BE0B11723370C187F4D7F1B9CD975AEC27667021B39CE5D`)

yolo11n-cls · 학습 v23456(2~6차 수집 train 4,996장 · **7클래스**) · 입력 **rectS 1120 = 1493×1120**(4:3 크롭을
비왜곡 리사이즈) · 30에폭 · 시드 2026 · ultralytics 8.4.138 기본 하이퍼파라미터(optimizer auto → AdamW lr0 0.000909) ·
last.pt. 근거: 11/3 완료된 해상도×가로세로비 3×3(27런)에서 **rectS 1120 이 미검·과검·정확도·동일 작동점 모두 1위**
(보고서 ⑪ `ml/reports/field-cls/v23456_resasp_interim_1101.md`, 노션 11/3). 시드는 운용 기준(미검 1차 · 과검 2차)으로
3개 중 최저 미검·공동 최저 과검인 s2026 을 골랐다(김대호 권고 — 교체 필요하면 파드의 s42/s1337 last.pt 로 대체 가능).

## ⚠️ 10/30 시연 묶음(demo_1030)과 다른 점 3가지

1. **7클래스다(오버랩 없음).** 10/30 재검토로 오버랩이 전부 정상/크랙으로 정정돼 클래스가 소멸했다.
   화면·DB 의 결함 종류 목록에서 오버랩을 빼야 한다.
2. **입력이 정사각 왜곡(800²)이 아니라 4:3 비왜곡 직사각(1493×1120)이다.**
3. **`YOLO(pt).predict()` 를 아예 쓰면 안 된다.** demo_1030 은 정사각이라 predict(imgsz=800)가 가능했지만,
   이 모델은 직사각 입력이라 predict 경로(정사각 전제·CenterCrop)가 전처리를 깨뜨린다.
   진입점은 `infer_field_rect.py` 의 `classify()`(수동 전처리 + forward, 하네스 `eval_field_cls.py --rect` 와 동일 경로)뿐이다.

## LLM·백엔드 연동 메모

1. 이 묶음은 분류 모델이다. 모델이 받는 입력은 "4:3 비드 크롭을 1493×1120 BILINEAR 리사이즈" 한 것 하나뿐이다.
2. 진입점: `import infer_field_rect as D` 뒤
   `D.load_photo(path)` → `D.select_bead_box(bb_model, im, device)` → `D.derive_crop_n(box, *im.size)`
   → `D.crop_image(im, crop_n)` → `D.classify(cls_model, crop_im, device, k=None)`.
   모델 객체(`YOLO(...)`)는 프로세스당 한 번만 만들어 재사용한다.
3. `classify()` 반환값: `judgement`(정상/결함) · `class`(영문) · `label`(한글) · `defect_score`(= 1−P(good)) ·
   `argmax_class` · `probs`(7클래스, 합 1) · `rule`. `k=None` 이면 argmax, `k` 를 주면 결함 점수 ≥ k 가 결함.
   5장 평균·보류·임계값 운용은 이 묶음 밖(백엔드 judgement)에서 정한다.
4. **클래스 7종(모델 내장 순서)**: `0 burnthrough 용락 · 1 crack 크레이터 크랙 · 2 good 정상 · 3 missing 작업 누락 ·
   4 offweld 편용접 · 5 overconvex 과볼록 · 6 porosity 기공`.
5. 바운딩 박스(BB) 모델은 10/30 과 동일한 10/25 채택본(`v4_s480_e30_seed2026_last.pt`, 노션 10/30 토글의
   `bbox_v4_s480_e30_seed2026_1030.zip`). 스크립트와 같은 폴더에 두면 `--bb` 없이 잡힌다.
   박스를 다른 데서 받으면 `--crop x y w h`(0~1 비율), 이미 크롭된 이미지면 `--cropped`.
6. **고정값(바꾸지 말 것)**: 입력 1493×1120 · BILINEAR · α 1.047 · β −0.02 · EXIF 회전 반영 · last.pt.
   무결성은 `SHA256SUMS`.
7. 속도(11/3 실측, 모델 순전파 배치 1): 로컬 CPU 약 188 ms/장 · V100 약 7 ms/장. 전처리·BB 포함 체인은
   800 기준 0.46 s/장(10/30)이었고 1120 직사각도 1 s 미만 — 현장 제약(건당 30초~2분)에 여유.
8. 성능 수치는 아래 표가 전부이며 **대외 주장 금지**. 질문·수정 요청은 김대호에게.

## 추론 규칙 (이대로만 쓸 것 — 어기면 다른 모델이 된다)

```
원본 사진 ─EXIF 회전 반영(ImageOps.exif_transpose)·RGB─▶ 바운딩 박스 1개(10/25 채택 검출 모델: imgsz 480 · conf 0.01 · 중앙 우선) 또는 사람이 그린 박스
  ─▶ 크롭 박스 = 박스 폭 ×1.047 · 4:3 · 세로 오프셋 −0.02bh (prefill_boxes.derive_crop_n)
  ─▶ 원본 해상도에서 round(비율×크기) 로 크롭 ─▶ 1493×1120 BILINEAR 리사이즈(왜곡 없음)
  ─▶ Resize→ToTensor→forward (classify() 그대로) ─▶ 7클래스 확률 → argmax(기본) 또는 결함 점수 = 1−P(good) ≥ k
```

```python
from ultralytics import YOLO
import infer_field_rect as D                     # 묶음의 스크립트를 그대로 import

bb, cls = YOLO("v4_s480_e30_seed2026_last.pt"), YOLO(D.CLS_WEIGHTS)
im = D.load_photo("사진.jpg")                    # EXIF 회전 반영 RGB
box, conf = D.select_bead_box(bb, im, "cpu")     # 바운딩 박스 1개(정규화 xyxy). 없으면 (None, None) → 사람이 그린다
crop_n = D.derive_crop_n(box, *im.size)          # [x, y, w, h] 0~1
result = D.classify(cls, D.crop_image(im, crop_n), "cpu")   # k=None → argmax, k=0.7 → 임계값 운용
```

## 성능 (val 630 = 정상 461 · 결함 169 · 라벨러 크롭 · 하네스 측정 · 시험셋 미개봉)

| 지표 | s2026(이 가중치) | 시드 3 평균 ± σ |
|---|---|---|
| 정확도(7클래스 argmax) | **0.8683** | 0.850 ± 0.013 |
| 미검(결함→정상) / 과검(정상→결함) | **43 / 8** | 45.0 ± 1.6 / 8.3 ± 0.5 |
| macro F1 | 0.530 | 0.458 |
| 크랙(59) / 기공(54) / 용락(31) / 과볼록(19) / 작업누락(4) / 편용접(2) F1 | 0.528 / 0.714 / 0.679 / 0.261 / 1.0 / 0 | 0.435 / 0.671 / 0.596 / 0.143 / 0.905 / 0 |
| 부품(126 = 결함 100 · 정상 26, OR 규칙) 놓침 / 오검 | 14 / 6 | 12.7 / 5.3 |
| 임계값 스윕 미검/과검 k=0.5 · 0.7 · 0.8 · 0.9 | 42/9 · 51/6 · 58/3 · 71/2 | 42.0/10.0 · 51.7/6.3 · 60.7/4.0 · 74.7/2.0 |

- 10/30 시연 모델(demo_1030, v2345 800str s2026)과 평가셋이 다르다(val 610 → 630, 오버랩 정정 반영). 직접 비교하려면
  보고서 ⑪ 의 세대 다리 절을 본다. 작업누락 F1 1.0 은 검증 4장뿐이라 읽지 않는다. 편용접(검증 2장)은 측정 불가.
- 10/30 시연 묶음과 같은 체인-검증(BB 크롭 vs 라벨러 크롭 대조)은 이 가중치에 대해 아직 안 했다.
  시연·현장 투입 전이라면 10/30 과 같은 대조(200장)를 먼저 돌리기를 권고.

## 하지 말 것

- `predict()` 직접 호출(정사각 CenterCrop — 이 모델은 직사각이라 무조건 깨진다) · 입력 크기 변경 · 다른 리사이즈 필터 · EXIF 회전 생략.
- `best.pt` 사용(채택 규칙은 last.pt 고정) · 시험셋(445, 봉인) 평가.
- 성능 수치의 대외 주장 · 가중치의 팀 외부 공개·배포(팀장 승인 전).

## 묶음 구성 · 재현

| 파일 | 용도 |
|---|---|
| `field_cls_v23456_11n_1120rectS_s2026_1103.pt` | 분류 가중치(rectS 1120 · s2026 · last) |
| `infer_field_rect.py` | 추론 예시 — 원본 사진 → BB → 4:3 크롭 → 1493×1120 → 분류 |
| `README.md` · `SHA256SUMS` | 이 문서 · 파일 해시 |

깃 저장소(`ml/field_cls/release/rectS1120_1103/`)에는 스크립트·README·해시만 있다(`*.pt` 는 .gitignore).
가중치는 노션 11/3 게시 zip 으로 받는다. 재현: 파드 런 `runs_cls/v23456_11n_1120rectS_s2026/`
(`queue_v23456_resasp.sh` · 데이터 `ds_v23456` · 평가 `eval_field_cls.py --rect 1493 1120`) · 저장소 `feature/ml-split`.
