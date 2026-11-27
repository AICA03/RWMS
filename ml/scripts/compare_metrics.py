"""주지표(mAP)가 목표 지표(F1@0.80)를 대리하는지 본다. 학습 0회.

왜 보나
  팀 규칙(v2.3 B-6)은 모델 비교 지표를 mAP 로 정했다 — "임계값 고정 F1 은 비교 왜곡"이라는
  이유다. 일반론으로는 옳다. mAP 는 임계값과 무관해 모델 품질을 더 깨끗하게 잰다.

  그런데 **목표는 macro F1@0.80 = 0.95** 이고 **서비스도 임계값 0.80 으로 판정한다.**
  둘이 다른 순서를 준다면, mAP 로 고른 모델이 정작 우리가 쓰는 지점에서 더 나쁠 수 있다.

  짝 비교 두 건(크기 s->m · 입력 native)에서 연속으로 두 지표의 판정이 갈렸다.
  우연인지 구조적인지 기존 격자로 확인한다.

    python scripts/compare_metrics.py
"""

from __future__ import annotations

import argparse
import glob
import itertools
import json
import statistics as st
import sys
from collections import defaultdict


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", default="/data/runs/fp_output")
    parser.add_argument("--split", default="splits/v2_661717_s42.json")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--seeds", type=int, default=5)
    args = parser.parse_args()

    cond = defaultdict(lambda: {"map": [], "f1": []})
    for f in sorted(glob.glob("%s/exp-00*/seed*/metrics.json" % args.runs)):
        d = json.load(open(f, encoding="utf-8"))
        c = d["conditions"]
        if c["split_file"] != args.split or c["epochs"] != args.epochs:
            continue
        cond[c["model"]]["map"].append(d["metrics"]["map"])
        cond[c["model"]]["f1"].append(d["metrics"]["macro"]["f1@0.80"])
    rows = [(k, st.mean(v["map"]), st.mean(v["f1"])) for k, v in cond.items() if len(v["map"]) == args.seeds]
    if len(rows) < 3:
        raise SystemExit("조건이 3개 미만이다")

    by_m = sorted(rows, key=lambda r: -r[1])
    by_f = sorted(rows, key=lambda r: -r[2])
    mi = {r[0]: i + 1 for i, r in enumerate(by_m)}
    fi = {r[0]: i + 1 for i, r in enumerate(by_f)}

    print("=" * 72)
    print("주지표 대 목표 지표 — 조건 %d개 (분할 %s · 시드 %d개)" % (len(rows), args.split, args.seeds))
    print("=" * 72)
    print("%-16s %9s %6s %10s %6s %7s" % ("조건", "mAP", "순위", "F1@0.80", "순위", "순위차"))
    for k, m, f in by_m:
        d = fi[k] - mi[k]
        print("%-16s %9.4f %6d %10.4f %6d %+7d%s" % (k, m, mi[k], f, fi[k], d, "  <-" if abs(d) >= 3 else ""))

    conc = sum(1 for a, b in itertools.combinations(rows, 2) if (a[1] - b[1]) * (a[2] - b[2]) > 0)
    tot = len(rows) * (len(rows) - 1) // 2
    print("-" * 72)
    print("같은 순서를 주는 쌍 %d/%d (%.1f%%) · 켄달 tau ≈ %.3f" % (conc, tot, 100 * conc / tot, 2 * conc / tot - 1))
    print("mAP 1위 %s (F1 %d위) · F1 1위 %s (mAP %d위)" % (by_m[0][0], fi[by_m[0][0]], by_f[0][0], mi[by_f[0][0]]))
    print()
    if by_m[0][0] != by_f[0][0]:
        print("→ **두 지표의 1위가 다르다. mAP 로 고른 모델이 우리가 쓰는 지점에서 최선이 아니다.**")
        print("   팀 규칙은 mAP 로 고르라 하고 목표는 F1@0.80 = 0.95 다. 스크럼 안건이다.")
    else:
        print("→ 1위는 같다. 다만 중위권 순서는 어긋날 수 있다.")
    print()
    print("⚠ 이 순위 자체가 **분할 하나(s42)에서** 나온 것이다. 5-fold 결과상 순위는 분할에")
    print("  따라 움직인다. 최종 선택은 fold 위에서, 부호 일관성과 함께 해야 한다.")


if __name__ == "__main__":
    main()
