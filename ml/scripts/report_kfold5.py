"""5-fold 교차검증 결과를 읽고, 단일 분할 판단과 무엇이 달라지는지 보여준다.

왜 이 대조가 핵심인가
  분할만 바꿨을 때 클래스별 AP 가 Undercut 0.6884~1.0000, Warping 0.6974~1.0000 으로
  움직였다. 표본 수는 분할마다 거의 같았으므로(최대/최소 1.00~1.14) 원인은
  "어느 세션이 평가에 들어갔나" 하나다.

  fold 는 195개 세션 전부를 정확히 한 번씩 평가에 넣는다. 그래서 fold 평균은
  데이터 전체를 쓴 추정이고, 단일 분할 값은 그중 한 번 뽑기다.
  **둘의 클래스 순위가 다르면, 단일 분할로 "어느 클래스가 약한가"를 말하면 안 된다.**

    python scripts/report_kfold5.py --runs /data/runs/fp_output --baseline exp-s3c30
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", default="/data/runs/fp_output")
    parser.add_argument("--prefix", default="kfold5-f")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--baseline", default="exp-s3c30", help="단일 분할 기준 (시드 평균)")
    parser.add_argument("--redraw-sigma", type=float, default=0.0507, help="독립 재추첨 σ 실측값")
    args = parser.parse_args()

    runs = Path(args.runs)
    folds, missing = [], []
    for k in range(args.folds):
        f = runs / ("%s%d" % (args.prefix, k)) / "seed42" / "metrics.json"
        (folds.append((k, load(f))) if f.exists() else missing.append(str(f)))
    if missing:
        print("아직 없는 fold %d개:" % len(missing))
        for m in missing:
            print("  ", m)
    if len(folds) < 2:
        raise SystemExit("fold가 2개 미만이라 집계할 수 없다")

    print("=" * 74)
    print("5-fold 교차검증 — fold %d개 (세션 195개를 정확히 한 번씩 평가)" % len(folds))
    print("=" * 74)
    print("%-6s %9s %9s %9s %7s" % ("fold", "mAP", "F1@0.80", "AUC", "val장수"))
    for k, d in folds:
        m = d["metrics"]
        print("%-6d %9.4f %9.4f %9.4f %7d" % (k, m["map"], m["macro"]["f1@0.80"], m["roc_auc_binary"], d["n_images"]))
    maps = [d["metrics"]["map"] for _, d in folds]
    f1s = [d["metrics"]["macro"]["f1@0.80"] for _, d in folds]
    print("-" * 74)
    print("%-6s %9.4f %9.4f" % ("평균", st.mean(maps), st.mean(f1s)))
    sd = st.stdev(maps) if len(maps) > 1 else 0.0
    print("%-6s %9.4f %9.4f   <- fold 간 표준편차" % ("표준편차", sd, st.stdev(f1s) if len(f1s) > 1 else 0.0))
    print()
    print("독립 재추첨 σ 실측 %.4f 대비 %.2f배" % (args.redraw_sigma, sd / args.redraw_sigma))
    print("  둘은 같은 것을 잰다 — 평가셋 구성이 바뀌면 점수가 얼마나 움직이나.")
    print("  fold 가 겹치지 않는다고 이 값이 작아지지는 않는다. 오히려 평가셋이 완전히")
    print("  달라지므로 재추첨과 비슷하거나 약간 크게 나오는 것이 정상이다.")
    print("  두 방법이 비슷한 값을 내면 그 자체가 σ 추정의 교차 검증이다.")
    print()
    print("  k-fold 가 주는 것은 작은 σ 가 아니라 두 가지다:")
    print("    · 모든 세션이 정확히 한 번씩 평가된다 (끝내 평가 안 되는 세션이 없다)")
    print("    · 합산 지표를 데이터 전체에서 한 번에 계산할 수 있다 (아래)")
    print("  fold 평균의 표준오차 = σ/√n = %.4f" % (sd / (len(maps) ** 0.5)))

    # ---- 합산(pooled) — fold 예측을 모아 한 번에 잰다 ----
    # 희귀 클래스는 fold 당 평가 세션이 1~2개뿐이라, 작은 표본의 AP 를 평균하는 것과
    # 전체를 모아 한 번 계산하는 것은 다른 추정량이다. 각 세션은 자기를 학습하지 않은
    # 모델이 예측했으므로 그대로 이어 붙일 수 있다. 이쪽이 맞는 추정이다.
    npzs = [runs / ("%s%d" % (args.prefix, k)) / "seed42" / "scores.npz" for k, _ in folds]
    pooled = None
    if all(f.exists() for f in npzs):
        parts = [np.load(f, allow_pickle=True) for f in npzs]
        labels = list(parts[0]["labels"])
        sc = np.concatenate([q["scores"] for q in parts])
        tr = np.concatenate([q["truth"] for q in parts])
        dirs = np.concatenate([q["directories"] for q in parts])
        print()
        print("=" * 74)
        print("합산 평가 — fold 예측을 모아 한 번에 (이미지 %d장 · 세션 %d개)" % (len(sc), len(set(dirs.tolist()))))
        print("=" * 74)
        dup = len(dirs) - len(set(dirs.tolist())) * 0  # 세션 중복 검사는 아래에서
        seen = {}
        for k, q in zip([k for k, _ in folds], parts):
            for d in set(q["directories"].tolist()):
                seen.setdefault(d, []).append(k)
        overlap = {d: v for d, v in seen.items() if len(v) > 1}
        print("세션이 두 fold 이상에 나타난 경우: %d건 %s" % (len(overlap), "(정상: 0건이어야 한다)" if not overlap else "!! 확인 필요"))
        pooled = {}
        for i, lab in enumerate(labels):
            n_pos = int(tr[:, i].sum())
            pooled[lab] = {
                "ap": float(average_precision_score(tr[:, i], sc[:, i])) if 0 < n_pos < len(tr) else None,
                "support": n_pos,
                "f1@0.80": float(f1_score(tr[:, i], sc[:, i] >= 0.8, zero_division=0)),
            }
        aps = [v["ap"] for v in pooled.values() if v["ap"] is not None]
        anomaly = sc.max(1)
        print("%-24s %8s %10s %8s" % ("클래스", "표본", "합산 AP", "F1@0.80"))
        for lab in sorted(pooled, key=lambda c: (pooled[c]["ap"] is None, pooled[c]["ap"])):
            v = pooled[lab]
            print("%-24s %8d %10s %8.4f" % (lab, v["support"], ("%.4f" % v["ap"]) if v["ap"] is not None else "n/a", v["f1@0.80"]))
        print("-" * 74)
        print("%-24s %8s %10.4f %8.4f" % ("mAP / macro F1", "", sum(aps) / len(aps),
              sum(v["f1@0.80"] for v in pooled.values()) / len(pooled)))
        print("%-24s %8s %10.4f" % ("이상탐지 AUC", "", roc_auc_score((tr.sum(1) > 0).astype(np.int8), anomaly)))
        print()
        print("fold 별 AP 를 평균한 값과 다르면, 다른 쪽이 아니라 **이 값**을 쓴다.")
    else:
        print()
        print("scores.npz 가 없는 fold가 있어 합산 평가를 건너뛴다.")

    # ---- 클래스별: fold 평균 대 단일 분할 ----
    per = {}
    for _, d in folds:
        for c, v in d["metrics"]["per_label"].items():
            per.setdefault(c, []).append(v["ap"])

    base_file = runs / args.baseline
    base = {}
    for sd_dir in sorted(base_file.glob("seed*/metrics.json")):
        for c, v in load(sd_dir)["metrics"]["per_label"].items():
            base.setdefault(c, []).append(v["ap"])

    print()
    print("=" * 74)
    print("클래스별 AP — fold 평균(데이터 전체) 대 단일 분할 %s(시드 평균)" % args.baseline)
    print("=" * 74)
    fold_rank = sorted(per, key=lambda c: st.mean(per[c]))
    base_rank = sorted(base, key=lambda c: st.mean(base[c])) if base else []
    print("%-24s %17s %17s %6s" % ("클래스", "fold 평균", "단일 분할", "순위차"))
    for c in fold_rank:
        fm, fs = st.mean(per[c]), (st.stdev(per[c]) if len(per[c]) > 1 else 0.0)
        if c in base:
            bm = st.mean(base[c])
            shift = base_rank.index(c) - fold_rank.index(c)
            print("%-24s %8.4f ±%.4f %8.4f%9s %+5d" % (c, fm, fs, bm, "", shift))
        else:
            print("%-24s %8.4f ±%.4f %17s" % (c, fm, fs, "-"))

    if base_rank:
        print()
        print("=" * 74)
        print("판정")
        print("=" * 74)
        fm_all = st.mean([st.mean(per[c]) for c in per])
        if pooled:
            pa = [v["ap"] for v in pooled.values() if v["ap"] is not None]
            print("합산 mAP %.4f  대  fold별 AP 평균 %.4f  (차이 %+.4f)"
                  % (sum(pa) / len(pa), fm_all, sum(pa) / len(pa) - fm_all))
            print("  차이가 크면 fold 당 평가 표본이 작아 fold별 AP 가 왜곡된 것이다. 합산값을 쓴다.")
            print()
        bm_all = st.mean([st.mean(base[c]) for c in base])
        print("클래스 평균 AP  fold %.4f  대  단일 분할 %.4f  (차이 %+.4f)" % (fm_all, bm_all, fm_all - bm_all))
        if fm_all < bm_all - 0.01:
            print("  fold 쪽이 낮다. 단일 분할의 평가셋은 층화 탐색으로 '고르게' 뽑은 것이라")
            print("  까다로운 세션이 덜 들어갔을 수 있다. fold는 전부를 한 번씩 본다.")
        print()

        # 집합이 바뀌었나(심각) 와 순서만 바뀌었나(덜 심각) 를 나눠 본다
        rank_src, rank_name = fold_rank, "fold 평균"
        if pooled:
            ok = [c for c in pooled if pooled[c]["ap"] is not None]
            rank_src = sorted(ok, key=lambda c: pooled[c]["ap"])
            rank_name = "합산"
        fset, bset = set(rank_src[:3]), set(base_rank[:3])
        print("하위 3개 — %s 기준: %s" % (rank_name, ", ".join(rank_src[:3])))
        print("           단일 분할: %s" % ", ".join(base_rank[:3]))
        print()
        if fset == bset:
            msg = "같은 클래스 3개다" + ("" if fold_rank[:3] == base_rank[:3] else " (순서만 다르다)")
            print("  구성: %s — 개선 대상 선정은 뒤집히지 않는다" % msg)
        else:
            print("  구성: **다르다.** fold에만 있는 것 %s · 단일 분할에만 있는 것 %s"
                  % (sorted(fset - bset) or "없음", sorted(bset - fset) or "없음"))
            print("  **단일 분할로 개선 대상을 고르면 안 된다.**")

        moved = [(abs(base_rank.index(c) - rank_src.index(c)), c) for c in rank_src]
        big = sorted((m for m in moved if m[0] >= 2), reverse=True)
        print()
        if big:
            print("  순위가 2칸 이상 움직인 클래스 %d개: %s" % (len(big), ", ".join("%s(%d칸)" % (c, n) for n, c in big)))
        else:
            print("  순위가 2칸 이상 움직인 클래스: 없음")

        # fold 간 편차가 큰 클래스는 fold 평균조차 믿기 어렵다 — 그대로 말해준다
        unstable = sorted(((st.stdev(per[c]) if len(per[c]) > 1 else 0.0), c) for c in per)[::-1][:3]
        print()
        print("  fold 간 편차가 큰 클래스 (fold 평균도 불안정하다):")
        for sdv, c in unstable:
            print("    %-24s ± %.4f  (fold %d개)" % (c, sdv, len(per[c])))


if __name__ == "__main__":
    main()
