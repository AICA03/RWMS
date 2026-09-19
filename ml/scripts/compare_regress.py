"""4단계 코드 변경 회귀 검증 — 재현 실행이 기준 실행과 같은 수치를 냈는지 본다.

imgsz를 [h, w]로 넓힌 변경이 기존 정사각 경로를 건드리면 0~3단계 결과가 전부
오염된다. 변환 자체는 로컬에서 텐서 단위로 동치를 확인했고(tests/test_transforms.py),
여기서는 ultralytics 쪽 — .train(imgsz=)에 긴 변을 넘기는 방식이 기존과 같은
학습 결과를 내는지 본다.

같은 시드·같은 하드웨어·deterministic=True이므로 완전히 같아야 한다.

    python scripts/compare_regress.py --base <기준 metrics.json> --new <재현 metrics.json>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KEYS = [
    ("metrics.map", lambda d: d["metrics"]["map"]),
    ("metrics.macro.f1@0.50", lambda d: d["metrics"]["macro"]["f1@0.50"]),
    ("metrics.roc_auc_binary", lambda d: d["metrics"]["roc_auc_binary"]),
    ("metrics.accuracy_12class", lambda d: d["metrics"]["accuracy_12class"]),
]
TOLERANCE = 1e-4


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="기준 실행의 metrics.json")
    parser.add_argument("--new", required=True, help="재현 실행의 metrics.json")
    args = parser.parse_args()

    base = json.loads(Path(args.base).read_text(encoding="utf-8"))
    new = json.loads(Path(args.new).read_text(encoding="utf-8"))

    print("기준 %s" % args.base)
    print("재현 %s" % args.new)
    for label, key in [("torch", "torch"), ("ultralytics", "ultralytics"), ("gpu", "gpu")]:
        b, n = base["environment"].get(key), new["environment"].get(key)
        mark = "" if b == n else "   <- 다르다. 완전 일치를 기대할 수 없다"
        print("  %-12s 기준 %s / 재현 %s%s" % (label, b, n, mark))
    print()

    worst = 0.0
    print("%-26s %12s %12s %12s" % ("지표", "기준", "재현", "차이"))
    for name, get in KEYS:
        b, n = float(get(base)), float(get(new))
        d = abs(b - n)
        worst = max(worst, d)
        print("%-26s %12.6f %12.6f %12.2e" % (name, b, n, d))

    print()
    if worst == 0.0:
        print("PASS — 완전히 동일하다. 변경이 기존 경로를 건드리지 않았다")
    elif worst <= TOLERANCE:
        print("PASS — 최대 차이 %.2e (허용 %.0e). 실질적으로 동일하다" % (worst, TOLERANCE))
    else:
        print("FAIL — 최대 차이 %.2e 가 허용 %.0e 를 넘는다." % (worst, TOLERANCE))
        print("       4단계 본 실험을 시작하면 안 된다. 원인을 먼저 찾는다.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
