# ml — 이미지 모델 실험 파이프라인

실험 조건을 config에 적으면 분할 → 학습 → 평가 → 보고서까지 한 줄로 도는 파이프라인이다.
`src/` 코드에는 실험 조건 숫자를 넣지 않는다. 모든 조건은 `experiments/configs/`의 YAML에 있다.

## 폴더

| 경로 | 내용 |
|---|---|
| `experiments/configs/` | 실험별 config. `exp-0000.yaml`이 기본값이고 나머지는 이것을 물려받는다 |
| `splits/` | 분할 파일. **`v2_661717_s42.json`이 확정본**이다. `ratio_scan.json`은 비율 후보 스캔 결과. `v2_661717_s{1,2,3,4}`는 분할 흔들림 측정용, `kfold5_s42test_f*`는 5-fold |
| `src/` | 분할 생성·데이터 준비·학습·평가 코드 |
| `scripts/` | 실험 큐 실행, 진행 상황 확인, 결과 회수, 보고서 생성 |
| `tests/` | 회귀 검사. `test_transforms.py`는 **입력 변환을 고치기 전에 기준값을 뜨고 고친 뒤 대조**한다 |
| `reports/` | 실험 보고서(md). docx·pdf는 저장소에 넣지 않는다 |
| `outputs/` | 실험별 수치(`metrics.json`). 가중치와 그림은 서버와 로컬에만 둔다 |

## 확정 사항 (2026-09-15)

- **분할 비율 66/17/17**, 배치(세션) 단위, 집합 간 교집합 0건 — 근거는 `reports/ratio-study/report.md`
- 분할을 바꿔야 하면 덮어쓰지 말고 새 버전을 발급한다. 비율이 다르면 이전 실험과 비교할 수 없다
- 채점 단위는 이미지 1장, 모델 비교 주지표는 mAP (요구사항 v2.3 B-6)

## ⚠️ 분할 흔들림을 먼저 보라 (2026-09-19 실측)

같은 모델·같은 설정·**학습 시드를 42로 고정**하고 분할만 바꾸면 mAP가 **0.8470~0.9769**로 움직인다
(σ **0.0507**). 시드만 바꿨을 때(±0.008)의 6배가 넘는다.

**클래스별로는 더 심하다** — Undercut σ 0.1661 · Warping 0.1497. 표본 수는 분할마다 거의 같다
(Warping은 다섯 분할 모두 정확히 250장, 전체 최대/최소 비 1.00~1.14).
원인은 **어느 세션이 평가에 들어갔느냐** 하나다.

**따라서:**
- 단일 분할로 "A가 B보다 낫다"를 주장하지 않는다. 차이가 0.05를 넘지 않으면 동률로 본다
- **희귀 클래스의 클래스별 지표는 단일 분할에서 아예 읽지 않는다**
- 개선 대상을 고르기 전에 `src/split_kfold.py`로 만든 5-fold로 확인한다.
  시드 5회를 fold 5회로 바꾸면 **비용이 같다**

자세한 내용은 `MODEL_COMPARISON.md` 4-8·4-9.

## 실행

데이터는 저장소에 없다. 경로는 `.env`의 `WELD_DATA_ROOT`로 받는다.

```bash
# 로컬 — 분할 생성
WELD_DATA_ROOT=<데이터 경로> python src/split.py --config experiments/configs/exp-0002.yaml

# 서버 — 전송 후 큐 실행 (SSH가 끊겨도 계속된다)
cd /data/fp_output && setsid nohup bash scripts/run_queue.sh > /data/runs/fp_output/queue.out 2>&1 < /dev/null &

# 진행 상황
ssh -p 32302 root@203.0.113.30 "python3 /data/fp_output/scripts/status.py"

# 로컬 — 결과 회수 후 보고서 생성
powershell -File scripts/fetch_results.ps1
WELD_DATA_ROOT=<데이터 경로> python scripts/report_ratio_study.py
```

서버 환경은 파이썬 3.8이다. 타입 표기를 쓰려면 파일 맨 위에 `from __future__ import annotations`를 넣는다.

## 주의

- Intel 데이터는 저장소에 넣지 않는다. 가공 이미지도 마찬가지다 (BR-01)
- 분할은 배치 단위로만 한다. 교집합이 하나라도 있으면 그 실험 결과는 폐기한다 (BR-02)
- 자세한 규칙은 [CLAUDE.md](CLAUDE.md), 진행 상황은 저장소 루트의 `HANDOFF_KDH.md`에 있다
