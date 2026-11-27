"""metrics.json이 담은 값이 보고서에 빠짐없이 실렸는지 검사한다.

왜 필요한가 — 어떤 값을 비교하게 될지 미리 알 수 없으므로 보고서에는 잰 것을 다 넣는다.
그런데 evaluate_cls.py가 새 지표를 내기 시작하면 보고서 생성기는 그것을 모른 채 지나간다.
이 검사는 그 누락을 사람이 발견하기 전에 잡는다.

규칙은 아래 RULES 하나뿐이다. metrics.json에 있는 경로가 RULES에 없으면 실패한다 —
새 지표를 추가하면 "보고서에 실을지 말지"를 반드시 한 번 결정하게 만드는 장치다.

사용: python scripts/check_report_coverage.py            (모든 실험 검사)
     python scripts/check_report_coverage.py exp-0014   (하나만)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
REPORTS = ROOT / "reports"

# 경로 → ("text", 보고서에 있어야 할 문자열) 또는 ("skip", 제외 이유)
# 클래스 이름 자리는 <c>로 쓴다.
RULES = {
    "exp.id": ("text", "exp-"),
    "exp.base": ("skip", "config 상속 관계라 보고서에 실을 값이 아니다"),
    "exp.note": ("text", ""),                      # 제목 줄에 들어간다
    "seed": ("text", "시드"),
    "evaluated_part": ("text", "평가 대상"),
    "n_images": ("text", "평가 대상"),
    "eval_start": ("text", "평가 시드"),
    "eval_seconds": ("text", "평가 시드"),
    "metrics.per_label.<c>.support": ("text", "표본"),
    "metrics.per_label.<c>.ap": ("text", "AP"),
    "metrics.per_label.<c>.f1@0.50": ("text", "F1@0.50"),
    "metrics.per_label.<c>.recall@0.50": ("text", "recall@0.50"),
    "metrics.per_label.<c>.f1@0.80": ("text", "F1@0.80"),
    "metrics.per_label.<c>.recall@0.80": ("text", "recall@0.80"),
    "metrics.macro.f1@0.50": ("text", "macro F1"),
    "metrics.macro.f1@0.80": ("text", "macro F1"),
    "metrics.micro.f1@0.50": ("text", "micro F1"),
    "metrics.micro.f1@0.80": ("text", "micro F1"),
    "metrics.map": ("text", "mAP"),
    "metrics.roc_auc_binary": ("text", "ROC-AUC"),
    "metrics.accuracy_12class": ("text", "12클래스 정확도"),
    "metrics.groups.thickness_3mm.classes": ("text", "두께 3mm"),
    "metrics.groups.thickness_3mm.n": ("text", "두께 3mm"),
    "metrics.groups.thickness_3mm.accuracy_within_group": ("text", "구분 정확도"),
    "metrics.groups.thickness_3mm.recall.<c>": ("text", "그룹 내 recall"),
    "metrics.groups.good_by_weld_type.<c>.n": ("text", "정상 이미지"),
    "metrics.groups.good_by_weld_type.<c>.false_positive": ("text", "오검출"),
    "metrics.groups.good_by_weld_type.<c>.false_positive_rate": ("text", "오검출률"),
    "metrics.files.confusion_matrix": ("text", "confusion_matrix"),
    "metrics.files.confusion_matrix_csv": ("text", "혼동행렬"),
    "metrics.files.pr_curves": ("text", "pr_curves"),
    "metrics.files.misclassified": ("text", "misclassified"),
    "cost.latency_ms_p50": ("text", "추론 지연"),
    "cost.latency_ms_p95": ("text", "추론 지연"),
    "cost.fps": ("text", "처리량"),
    "cost.params_m": ("text", "파라미터 수"),
    "cost.gflops": ("text", "FLOPs"),
    "cost.model_size_mb": ("text", "모델 파일 크기"),
    "cost.batch": ("text", "측정 조건"),
    "cost.precision": ("text", "측정 조건"),
    "conditions.split_file": ("text", "분할 파일"),
    "conditions.split_created": ("text", "분할 파일"),
    "conditions.manifest_sha256_head": ("text", "manifest 해시"),
    "conditions.ratios.<c>": ("text", "분할 비율"),
    "conditions.split_totals.<c>.batches": ("text", "분할 결과(배치)"),
    "conditions.split_totals.<c>.images": ("text", "분할 결과(이미지)"),
    "conditions.split_totals.<c>.samples": ("text", "분할 결과(샘플)"),
    "conditions.imgsz": ("text", "입력 크기"),
    "conditions.resize_mode": ("text", "크기 조정"),
    "conditions.augment": ("text", "증강"),
    "conditions.model": ("text", "모델"),
    "conditions.epochs": ("text", "에폭"),
    "conditions.batch": ("text", "에폭 · 배치"),
    "conditions.amp": ("text", "AMP"),
    "conditions.threshold": ("text", "F1@0.80"),
    "environment.python": ("text", "python"),
    "environment.torch": ("text", "torch"),
    "environment.ultralytics": ("text", "ultralytics"),
    "environment.gpu": ("text", "GPU"),
    "environment.host": ("text", "호스트"),
}

# 단계·비교 보고서(reports/<이름>/report.md)에 반드시 있어야 하는 것.
# 실험별 보고서와 달리 metrics.json 대조가 안 되므로 항목을 직접 적는다.
STUDY_REQUIRED = {
    "클래스별 AP 비교표": "클래스별 AP",
    "클래스별 recall 비교표": "클래스별 recall",
    "결함을 정상으로 놓친 비율": "정상(Good)으로 놓친 비율",
    "정상(Good) 클래스 절": "정상(Good)은 분할에서 빼지 않았다",
    "조건별 추론 비용": "GFLOPs",
    "시드별 흔들림": "표준편차",
    "실행 조건·재현 방법": "manifest 해시",
}

# 위 요구에서 빼는 경우. 반드시 이유를 적는다 — 이유 없이 빼지 않는다.
STUDY_EXEMPT = {
    ("ratio-study", "조건별 추론 비용"): "비율만 비교했고 모델이 전 조건 동일(yolo11n-cls)이라 비용이 같다",
}

# metrics.json 밖에 있지만 실험별 보고서에 반드시 있어야 하는 것
EXTRA = {
    "혼동행렬 12클래스 표": "12클래스 혼동행렬",
    "결함을 정상으로 놓친 비율": "정상으로 판정",
    "정상(Good) 클래스 절": "정상(Good)은 분할에서 빼지 않았다",
}

CLASS_LEVEL = ("per_label", "recall", "good_by_weld_type", "ratios", "split_totals")


def paths(obj, prefix=""):
    """metrics.json의 잎 경로를 모은다. 클래스 이름 자리는 <c>로 접는다."""
    out = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            parent = prefix.split(".")[-1]
            key = "<c>" if parent in CLASS_LEVEL else k
            out |= paths(v, "%s.%s" % (prefix, key) if prefix else key)
    else:
        out.add(prefix)
    return out


def check(exp: str) -> list:
    metrics = sorted((OUT / exp).glob("seed*/metrics.json"))
    report = REPORTS / exp / "report.md"
    if not metrics:
        return ["%s: metrics.json이 없다" % exp]
    if not report.exists():
        return ["%s: 보고서(%s)가 없다" % (exp, report)]
    data = json.loads(metrics[0].read_text(encoding="utf-8"))
    text = report.read_text(encoding="utf-8")

    problems = []
    for path in sorted(paths(data)):
        rule = RULES.get(path)
        if rule is None:
            problems.append("%s: **규칙 없음** `%s` — 새 지표다. 보고서에 실을지 정하고 RULES에 추가한다" % (exp, path))
        elif rule[0] == "text" and rule[1] and rule[1] not in text:
            problems.append("%s: 보고서에 빠짐 `%s` (찾은 문자열: '%s')" % (exp, path, rule[1]))
    for name, needle in EXTRA.items():
        if needle not in text:
            problems.append("%s: 보고서에 빠짐 — %s" % (exp, name))
    return problems


def check_study(name: str) -> list:
    """단계·비교 보고서 검사. 실험별 보고서가 아니라 outputs 대조가 불가능하다."""
    report = REPORTS / name / "report.md"
    text = report.read_text(encoding="utf-8")
    return ["%s: 보고서에 빠짐 — %s ('%s')" % (name, label, needle)
            for label, needle in STUDY_REQUIRED.items()
            if needle not in text and (name, label) not in STUDY_EXEMPT]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    targets = sys.argv[1:] or sorted(p.name for p in OUT.iterdir()
                                     if p.is_dir() and (REPORTS / p.name / "report.md").exists())
    problems = []
    for exp in targets:
        problems += check(exp)
    # outputs 폴더가 없는 보고서 = 단계·비교 보고서
    studies = sorted(p.name for p in REPORTS.iterdir()
                     if (p / "report.md").exists() and not (OUT / p.name).exists())
    for name in studies:
        problems += check_study(name)
    targets = list(targets) + studies
    for line in problems:
        print(line)
    print()
    print("검사 대상 %d건 · 문제 %d건" % (len(targets), len(problems)))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
