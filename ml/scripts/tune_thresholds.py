"""클래스별 임계값을 조각 교차로 고르고, 고르지 않은 조각에서 잰다. 학습 0회.

왜 이렇게 하나
  지금은 전 클래스가 공통 임계값 0.80 이다(팀 기본값). 클래스마다 최적점이 다르면
  그것만으로 F1 이 오른다 — 재학습 없이.

  그런데 **같은 데이터로 임계값을 고르고 그 데이터에서 평가하면 부풀려진다.**
  조각 k 를 빼고 나머지로 임계값을 고른 뒤 조각 k 에서 재는 식으로 다섯 번 돌린다.
  이러면 "실제로 얻을 수 있는 이득"이 나온다. 부풀린 값도 함께 찍어 차이를 보여준다.

  시험셋은 열지 않는다. 최종 임계값은 7단계 전에 검증셋에서 확정한다(v2.3 B-6).

    python scripts/tune_thresholds.py --prefix kfold5m-f
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import f1_score


def load(runs: Path, prefix: str, folds: int):
    out = []
    for k in range(folds):
        f = runs / ("%s%d" % (prefix, k)) / "seed42" / "scores.npz"
        if f.exists():
            z = np.load(f, allow_pickle=True)
            out.append((k, z["scores"], z["truth"], list(z["labels"])))
    return out


def best_th(sc, tr, grid):
    """한 클래스의 F1 을 최대로 하는 임계값."""
    b, bt = -1.0, 0.8
    for t in grid:
        f = f1_score(tr, sc >= t, zero_division=0)
        if f > b:
            b, bt = f, t
    return bt, b


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", default="/data/runs/fp_output")
    parser.add_argument("--prefix", default="kfold5-f")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--base-th", type=float, default=0.8)
    args = parser.parse_args()

    data = load(Path(args.runs), args.prefix, args.folds)
    if len(data) < 2:
        raise SystemExit("조각이 2개 미만이라 교차로 고를 수 없다")
    labels = data[0][3]
    grid = np.round(np.arange(0.05, 0.96, 0.01), 2)

    print("=" * 76)
    print("클래스별 임계값 — 조각 교차 (%s · 조각 %d개)" % (args.prefix, len(data)))
    print("=" * 76)

    fixed_f1, honest_f1, chosen = [], [], {c: [] for c in labels}
    for k, sc_k, tr_k, _ in data:
        others = [(s, t) for kk, s, t, _ in data if kk != k]
        so = np.concatenate([s for s, _ in others])
        to = np.concatenate([t for _, t in others])
        ff, hf = [], []
        for i, c in enumerate(labels):
            ff.append(f1_score(tr_k[:, i], sc_k[:, i] >= args.base_th, zero_division=0))
            t, _ = best_th(so[:, i], to[:, i], grid)
            chosen[c].append(t)
            hf.append(f1_score(tr_k[:, i], sc_k[:, i] >= t, zero_division=0))
        fixed_f1.append(np.mean(ff))
        honest_f1.append(np.mean(hf))
        print("조각 %d — 공통 %.2f: %.4f   클래스별(다른 조각에서 고름): %.4f   %+.4f"
              % (k, args.base_th, fixed_f1[-1], honest_f1[-1], honest_f1[-1] - fixed_f1[-1]))

    # 부풀린 값 — 같은 데이터로 고르고 같은 데이터에서 잰다 (참고용)
    sa = np.concatenate([s for _, s, _, _ in data])
    ta = np.concatenate([t for _, _, t, _ in data])
    opt_same, opt_th = [], {}
    for i, c in enumerate(labels):
        t, f = best_th(sa[:, i], ta[:, i], grid)
        opt_th[c] = t
        opt_same.append(f)
    fixed_all = np.mean([f1_score(ta[:, i], sa[:, i] >= args.base_th, zero_division=0) for i in range(len(labels))])

    d = np.array(honest_f1) - np.array(fixed_f1)
    print("-" * 76)
    print("평균 — 공통 %.2f: %.4f   클래스별: %.4f   차이 %+.4f (표준오차 %.4f · 부호 %d/%d)"
          % (args.base_th, np.mean(fixed_f1), np.mean(honest_f1), d.mean(),
             d.std(ddof=1) / len(d) ** 0.5 if len(d) > 1 else float("nan"),
             sum(1 for x in d if x > 0), len(d)))
    print()
    print("참고 — 같은 데이터로 고르고 같은 데이터에서 재면 %.4f 다(공통 %.4f 대비 %+.4f)."
          % (np.mean(opt_same), fixed_all, np.mean(opt_same) - fixed_all))
    print("       이 값은 **부풀려진 것**이다. 위의 교차 결과가 실제로 얻을 수 있는 이득이다.")
    print()
    print("%-34s %10s %12s %10s" % ("클래스", "합산 최적", "조각별 선택", "안정성"))
    for c in labels:
        v = chosen[c]
        spread = max(v) - min(v)
        tag = "  <- 흔들린다" if spread > 0.3 else ""
        print("%-34s %10.2f %12s %10.2f%s" % (c, opt_th[c], " ".join("%.2f" % x for x in v), spread, tag))
    print()
    print("조각마다 고른 값이 크게 다른 클래스는 임계값을 고정하기 어렵다 — 표본이 적다는 뜻이다.")


if __name__ == "__main__":
    main()
