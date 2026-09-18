# 3단계 — 태스크 비교 실험

검출(A) · 세그멘테이션(B) · 분류 기본형(C) · 분류 헤드변경형(D)을 `yolo11s` 백본으로
통일해 비교한다. 기존 비교(`모델비교_최종`, 09-18)가 모델 크기·헤드·에폭·증강·시드
다섯 축을 동시에 바꾼 채 결론을 냈기 때문에 다시 측정한다.

설계안: https://claude.ai/code/artifact/239a4fe4-3c9d-4fb7-8c92-77ca4f7fabef

## 원본 코드와 이 폴더의 관계

**원본은 고치지 않았다.** `C:\workspace\detect_seg` 와 `C:\workspace\cls_head_change`
는 그대로 두고, 필요한 것만 여기에 복사해 우리 환경에 맞췄다.

| 여기 | 원본 | 무엇을 바꿨나 |
|---|---|---|
| `src/train_det.py` | `detect_seg/code/colab_box_v9.ipynb` | Colab 의존(드라이브 마운트·`/content` 경로·셸 매직) 제거, 경로를 인자로, `workers` 8→4(컨테이너 CPU 한도), 예측을 conf 0.01로 저장 |
| `src/make_seg_labels.py` | `colab_seg_v9.ipynb` 셀 2 | 같은 이유. 마스크를 `labels_seg/`에 쓰고 채움비 통계를 JSON으로 남긴다 |
| `src/viz.py` | `colab_seg_v9.ipynb` 셀 9 | 모델을 다시 돌리지 않고 **예측 원본만 읽어** 그린다 |
| `src/score_cost.py` | `colab_seg_v9.ipynb` 셀 6 | 같은 구조. 분류(head) 경로 추가 |
| `src/cls_head/` | `cls_head_change/*.py` | 아래 표 참조 |

### `cls_head/` 수정 내역

| 수정 | 이유 |
|---|---|
| 각 `.py` 맨 위에 `from __future__ import annotations` | 파드가 Python 3.8.10 인데 코드는 3.12 전제다. `list[Path]` 같은 3.9+ 어노테이션이 import 시점에 `TypeError` 를 낸다. 구문 검사는 통과하므로 겉으로는 멀쩡해 보인다 |
| `losses.py` — `collections.abc.Callable` → `typing.Callable` | 모듈 레벨 대입문(`Criterion = Callable[[...]]`)이라 위 한 줄로는 안 풀린다. 3.8 은 `collections.abc.Callable` 을 subscript 할 수 없다 |
| `dataset.py` — `build_transforms(..., augment)` 추가 | **C(exp-0013)가 증강 없이 학습했다.** 켜둔 채 비교하면 기존 보고서가 저지른 교란(증강 유무)을 그대로 반복한다. 증강은 5단계의 비교 축이다 |
| `dataset.py` — `load_image(..., draft)` 추가 | `draft` 축소 디코딩은 C(ultralytics 전체 디코딩)와 다른 전처리다. 헤드 효과에 섞인다 |
| `dataset.py` — `PREPROCESS_VERSION` `"stretch"` → `"stretch-stage3"` | 원저자가 **"이 구간의 무엇이든 바꾸면(예: draft 제거) 이 값도 바꿔야 한다"** 고 명시했다. 이제 구버전 체크포인트 로드가 의도대로 거부된다 |
| `train.py` — `--augment` · `--draft` 플래그와 `RUN_CONFIG_DEFAULTS` 등록 | 데이터 정체성에 속하므로 체크포인트에 기록되고 재개 시 변경이 거부되어야 한다 |

**기본값을 뒤집지 않았다.** `build_transforms` 의 `augment` 기본값은 원본대로 `True` 다 —
인자를 안 넘기는 호출자의 동작이 조용히 바뀌면 안 되기 때문이다. `draft` 만 `False` 인데,
`predict.py` 가 인자 없이 부르므로 여기가 `True` 면 학습과 추론의 디코딩이 어긋난다
(원저자가 경고한 바로 그 상황이다).

**원저자 테스트 95개가 전부 통과한다.** 인자 레지스트리 완전성 검사도 포함된다.

## 비교 축

| 축 | 질문 | 참여 | 표본 |
|---|---|---|---|
| **1 (주)** | 결함이 있나 없나 | A·B·C·D | 박싱 ∩ 공식 val **217장** |
| 2 | 무슨 결함인가 | C·D | 공식 val 3,545장 |
| 3 | 어디에 있나 | A·B | 박싱 1,031장 5조각 |
| 4 | 비용 | 전부 | 동일 환경 |

축 1은 네 태스크를 모두 "이미지 1장 → 이상 점수 하나"로 환산한다. 분류는 결함 10종
점수의 최댓값, 검출·세그는 예측 conf 의 최댓값이다. 서비스 판정 단위가 이미지 1장이므로
(v2.3 B-6) 인위적 환산이 아니라 운용 형태다.

## 실행

```bash
# 0. 데이터 검증과 공통 평가셋 확정 (여기서 시험셋 오염을 막는다)
python3 src/prepare_data.py --zip <weld_1cls_v9.zip> \
  --data-root <manifest.csv 가 있는 폴더> --split-file ../splits/v2_661717_s42.json \
  --extract-to /data/data/stage3/weld_1cls_v9

# 1. 세그 정답 마스크 (사람 박스를 프롬프트로 SAM)
python3 src/make_seg_labels.py --boxing-root <박싱폴더> \
  --weights-dir /data/work/weights --out-json /data/runs/stage3/mask_fill.json

# 2~4. 큐 세 개를 연달아 건다. 앞 큐가 끝나면 다음이 자동으로 이어진다
setsid nohup bash scripts/run_queue.sh  > /data/runs/stage3/queue.log  2>&1 < /dev/null & disown
setsid nohup bash scripts/run_phase2.sh > /data/runs/stage3/phase2.log 2>&1 < /dev/null & disown
setsid nohup bash scripts/run_phase3.sh > /data/runs/stage3/phase3.log 2>&1 < /dev/null & disown

# 진행 상황
cat /data/runs/stage3/queue_status.txt
```

| 큐 | 내용 |
|---|---|
| `run_queue.sh` | A 검출 5조각 → D 분류 5시드 |
| `run_phase2.sh` | 분류 예측 덤프(C·D·참고선) → 축1·축3 채점 → 시각화 → B 세그 5조각 → 최종 채점 |
| `run_phase3.sh` | D 축2 전체 val 평가 → 비용 측정 → 보고서 |

한 단계가 실패해도 멈추지 않는다. 실패를 `queue_status.txt` 에 적고 다음으로 넘어간다.

## 주의할 것

**샘플ID는 유일하지 않다.** 20개가 두 배치에 함께 있고(`overlap_1_03-22-23_BSK46` 은
공식 val, `overlap_1_03-22-23_Fe410` 은 공식 train), 박싱 1,031장 중 14장이 여기 걸린다.
샘플ID만으로 배치를 잇는 방식은 `os.listdir` 순서에 따라 결과가 달라져, 같은 코드가
Windows 에서 val 210장, 파드에서 224장을 냈다. **둘 다 틀렸고 정답은 217장이다.**
`prepare_data.py` 가 원본 파일명까지 보고 확정한다.

**배치 이름의 숫자 접두는 이름의 일부다.** 접두를 떼고 공식 분할과 맞추면
`11_excessive_convexity_1_…` 이 `excessive_convexity_1_…` 이라는 다른 배치와 잘못
연결되어 "시험셋 오염" 이라는 거짓 경보가 난다. 원본 이름으로만 대조한다.

**ultralytics 분류기는 eval 모드에서 이미 softmax 를 건 확률을 낸다.** 한 번 더 걸면
분포가 평평해져 이상 점수가 뭉개진다. `ml/src/evaluate_cls.py` 와 같은 가드를 쓴다.
