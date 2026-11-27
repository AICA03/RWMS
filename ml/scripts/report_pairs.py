"""짝 비교 — 같은 조각에서 조건 하나만 바꿨을 때의 차이를 읽는다.

왜 짝으로 보나
  조각마다 난이도가 크게 다르다(기준선 mAP 0.8896~0.9953). 두 조건을 **같은 조각**에서
  돌리면 그 난이도가 양쪽에 똑같이 걸리므로 차이에서 상쇄된다.
  조각별 차이의 **부호가 일관되는지**가 표준편차보다 강한 증거다.

  이것이 분할 σ 0.05 를 채택 기준선으로 쓰면 안 되는 이유이기도 하다 —
  σ 0.05 는 "이 모델의 점수가 얼마인가"의 불확실성이지 "A가 B보다 나은가"의 불확실성이 아니다.

    python scripts/report_pairs.py --base kfold5-f --cmp kfold5m-f --label "크기 s->m"
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, f1_score


def fold_metrics(runs: Path, prefix: str, k: int):
    p = runs / ("%s%d" % (prefix, k)) / "seed42" / "metrics.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def pooled(runs: Path, prefix: str, fold_ids):
    """조각 예측을 모아 한 번에 계산한다 (희귀 클래스는 조각별 평균이 왜곡된다).

    fold_ids 는 **양쪽이 공통으로 가진 조각**이어야 한다. 서로 다른 조각 집합을 모아
    비교하면 평가 데이터 자체가 달라져 아무 의미가 없다.
    """
    zs = []
    for k in fold_ids:
        f = runs / ("%s%d" % (prefix, k)) / "seed42" / "scores.npz"
        if f.exists():
            zs.append(np.load(f, allow_pickle=True))
    if not zs:
        return None, None
    labels = list(zs[0]["labels"])
    sc = np.concatenate([z["scores"] for z in zs])
    tr = np.concatenate([z["truth"] for z in zs])
    out = {}
    for i, lab in enumerate(labels):
        n = int(tr[:, i].sum())
        out[lab] = {
            "ap": float(average_precision_score(tr[:, i], sc[:, i])) if 0 < n < len(tr) else None,
            "f1": float(f1_score(tr[:, i], sc[:, i] >= 0.8, zero_division=0)),
            "n": n,
        }
    return out, len(sc)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", default="/data/runs/fp_output")
    parser.add_argument("--base", default="kfold5-f")
    parser.add_argument("--cmp", required=True)
    parser.add_argument("--label", default="")
    parser.add_argument("--folds", type=int, default=5)
    args = parser.parse_args()
    runs = Path(args.runs)

    pairs = []
    for k in range(args.folds):
        a, b = fold_metrics(runs, args.base, k), fold_metrics(runs, args.cmp, k)
        if a and b:
            pairs.append((k, a, b))
    if not pairs:
        raise SystemExit("짝지을 조각이 없다 — 아직 안 끝났을 수 있다")

    print("=" * 78)
    print("짝 비교 — %s   (%s 대 %s · 조각 %d개)" % (args.label or args.cmp, args.base, args.cmp, len(pairs)))
    if len(pairs) < args.folds:
        print("⚠ 조각 %d/%d 만 끝났다. 잠정 결과다." % (len(pairs), args.folds))
    print("=" * 78)
    print("%-6s %10s %10s %10s   %10s %10s %10s" % ("조각", "기준 mAP", "비교 mAP", "차이", "기준 F1", "비교 F1", "차이"))
    dm, df = [], []
    for k, a, b in pairs:
        am, bm = a["metrics"]["map"], b["metrics"]["map"]
        af, bf = a["metrics"]["macro"]["f1@0.80"], b["metrics"]["macro"]["f1@0.80"]
        dm.append(bm - am); df.append(bf - af)
        print("%-6d %10.4f %10.4f %+10.4f   %10.4f %10.4f %+10.4f" % (k, am, bm, bm - am, af, bf, bf - af))
    print("-" * 78)
    n = len(dm)
    mm, ff = st.mean(dm), st.mean(df)
    sd = st.stdev(dm) if n > 1 else 0.0
    se = sd / (n ** 0.5) if n > 1 else float("nan")
    pos = sum(1 for d in dm if d > 0)
    print("%-6s %21s %+10.4f   %21s %+10.4f" % ("평균", "", mm, "", ff))
    print()
    sdf = st.stdev(df) if n > 1 else 0.0
    sef = sdf / (n ** 0.5) if n > 1 else float("nan")
    posf = sum(1 for d in df if d > 0)
    print("%-10s %28s %28s" % ("", "mAP", "macro F1@0.80"))
    print("%-10s %12.4f (SE %.4f) %12.4f (SE %.4f)" % ("평균 차이", mm, se, ff, sef))
    print("%-10s %20d/%d %20d/%d" % ("부호 일관", pos, n, posf, n))
    print()
    print("**부호 일관성이 기준선보다 중요하다.** 같은 조각을 썼으므로 조각 난이도는 상쇄됐는데도")
    print("부호가 갈린다면, 그것은 조건과 분할이 **상호작용**한다는 뜻이다 — 즉 어느 쪽이 나은지가")
    print("어떤 데이터를 쓰느냐에 달려 있다. 이때는 기준선을 올리는 것으로 해결되지 않는다.")
    print()
    if n < 2:
        print("판정: 조각이 1개뿐이라 판정하지 않는다. 최소 3개는 있어야 부호 일관성을 볼 수 있다.")
    elif abs(mm) > 2 * se and pos in (0, n):
        print("판정: **일관된 차이다.** 모든 조각에서 방향이 같고 평균이 표준오차의 %.1f배다." % abs(mm / se))
    elif pos in (0, n):
        print("판정 (mAP): 방향은 모든 조각에서 같으나 크기가 작다(표준오차의 %.1f배)." % (abs(mm / se) if se else 0))
    else:
        print("판정 (mAP): **조각마다 방향이 갈린다(%d/%d). 순위가 분할에 의존한다.**" % (pos, n))
    if n >= 2:
        if posf in (0, n):
            mark = "**일관**" if abs(ff) > 2 * sef else "일관(크기는 작다)"
            print("판정 (F1) : %s — %d/%d 조각에서 같은 방향, 표준오차의 %.1f배" % (mark, posf, n, abs(ff / sef) if sef else 0))
        else:
            print("판정 (F1) : 조각마다 방향이 갈린다(%d/%d)." % (posf, n))
        if (pos in (0, n)) != (posf in (0, n)):
            print()
            print("  ⚠ 두 지표의 판정이 다르다. mAP 는 순위 능력, F1@0.80 은 운용 임계값에서의 성적이다.")
            print("     서비스가 임계값 0.80 으로 판정하므로 F1 쪽이 실제 효용에 가깝다 —")
            print("     다만 팀 규칙상 모델 비교 주지표는 mAP 다. 둘을 함께 보고한다.")
    print()
    print("참고 — 분할 σ 0.05 는 여기에 쓰지 않는다. 같은 조각을 썼으므로 조각 난이도는 상쇄됐다.")
    if n > 1:
        print("      비교해야 할 값은 위의 표준오차 %.4f 다." % se)

    # 클래스별 합산 비교
    common = [k for k, _, _ in pairs]
    pa, na = pooled(runs, args.base, common)
    pb, nb = pooled(runs, args.cmp, common)
    if pa and pb and na == nb:
        print()
        print("=" * 78)
        print("클래스별 합산 비교 — 공통 조각 %s · 양쪽 모두 %d장" % (common, na))
        print("=" * 78)
        print("%-24s %9s %9s %9s   %9s %9s %9s" % ("클래스", "기준AP", "비교AP", "차이", "기준F1", "비교F1", "차이"))
        rows = []
        for c in pa:
            if c not in pb or pa[c]["ap"] is None or pb[c]["ap"] is None:
                continue
            rows.append((pb[c]["ap"] - pa[c]["ap"], c))
        for d, c in sorted(rows):
            print("%-24s %9.4f %9.4f %+9.4f   %9.4f %9.4f %+9.4f"
                  % (c, pa[c]["ap"], pb[c]["ap"], d, pa[c]["f1"], pb[c]["f1"], pb[c]["f1"] - pa[c]["f1"]))
        aps_a = [v["ap"] for v in pa.values() if v["ap"] is not None]
        aps_b = [pb[c]["ap"] for c in pa if c in pb and pb[c]["ap"] is not None]
        print("-" * 78)
        print("%-24s %9.4f %9.4f %+9.4f   %9.4f %9.4f %+9.4f"
              % ("mAP / macro F1", sum(aps_a) / len(aps_a), sum(aps_b) / len(aps_b),
                 sum(aps_b) / len(aps_b) - sum(aps_a) / len(aps_a),
                 sum(v["f1"] for v in pa.values()) / len(pa),
                 sum(pb[c]["f1"] for c in pa if c in pb) / len(pa),
                 sum(pb[c]["f1"] for c in pa if c in pb) / len(pa) - sum(v["f1"] for v in pa.values()) / len(pa)))


if __name__ == "__main__":
    main()
