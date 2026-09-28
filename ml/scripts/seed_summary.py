"""한 조건을 시드별로 합산해 평균 ± 표준편차를 낸다 (v2.3 B-6 의 시드 3개 보고 형식).

합산이 맞는 추정량이다 — 희귀 클래스는 조각당 평가 세션이 1~2개뿐이라 조각별 지표를
평균하면 왜곡된다(13차). 그래서 시드마다 5조각을 먼저 합산하고, 그 합산값들로 평균을 낸다.

사용: python scripts/seed_summary.py hp1 [--checkpoint last] [--target 0.95]
"""

from __future__ import annotations

import argparse
import glob
import json
import os

import numpy as np

RUNS = "/data/runs/fp_output"
THRESHOLD = 0.80


def average_precision(truth: np.ndarray, score: np.ndarray) -> float:
    order = np.argsort(-score)
    y = truth[order]
    tp = np.cumsum(y)
    precision = tp / np.arange(1, len(y) + 1)
    recall = tp / max(y.sum(), 1)
    return float(np.sum(np.diff(np.concatenate(([0.0], recall))) * precision))


def pooled(prefix: str, seed: int, checkpoint: str):
    sub = "" if checkpoint == "best" else "/eval_%s" % checkpoint
    scores, truth, labels, aucs, epochs = [], [], None, [], []
    for path in sorted(glob.glob("%s/%s-f*/seed%d%s/scores.npz" % (RUNS, prefix, seed, sub))):
        data = np.load(path, allow_pickle=True)
        scores.append(data["scores"])
        truth.append(data["truth"])
        labels = [str(x) for x in data["labels"]]
        meta_path = os.path.join(os.path.dirname(path), "metrics.json")
        if os.path.exists(meta_path):
            meta = json.load(open(meta_path, encoding="utf-8"))
            aucs.append(meta["metrics"]["roc_auc_binary"])
            epochs.append((meta.get("conditions") or {}).get("epochs_ran"))
    if not scores:
        return None
    s = np.concatenate(scores)
    t = np.concatenate(truth)
    per_class = {}
    for j, lab in enumerate(labels):
        y = t[:, j]
        pred = (s[:, j] >= THRESHOLD).astype(np.int8)
        tp = int(((pred == 1) & (y == 1)).sum())
        fp = int(((pred == 1) & (y == 0)).sum())
        fn = int(((pred == 0) & (y == 1)).sum())
        per_class[lab] = {"f1": 2 * tp / max(2 * tp + fp + fn, 1), "ap": average_precision(y, s[:, j])}
    defect = t.sum(1) > 0
    flagged = (s >= THRESHOLD).any(1)
    return {
        "seed": seed,
        "folds": len(scores),
        "n": len(s),
        "macro_f1": float(np.mean([v["f1"] for v in per_class.values()])),
        "map": float(np.mean([v["ap"] for v in per_class.values()])),
        "auc": float(np.mean(aucs)) if aucs else None,
        "burn_f1": per_class.get("Burnthrough", {}).get("f1"),
        "miss": float((defect & ~flagged).sum() / max(int(defect.sum()), 1)),
        "fpr": float(((~defect) & flagged).sum() / max(int((~defect).sum()), 1)),
        "per_class": per_class,
        "epochs": [e for e in epochs if e],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", help="실행 id 접두사 (예: hp1, hpc-v8x)")
    parser.add_argument("--checkpoint", default="last", choices=["best", "last"])
    parser.add_argument("--seeds", default="42,1337,2026")
    parser.add_argument("--target", type=float, default=0.95)
    args = parser.parse_args()

    rows = [pooled(args.prefix, int(x), args.checkpoint) for x in args.seeds.split(",")]
    rows = [r for r in rows if r]
    if not rows:
        raise SystemExit("결과가 없다: %s" % args.prefix)

    print("%s — 시드별 5조각 합산 (%s.pt 기준 · 임계값 %.2f)" % (args.prefix, args.checkpoint, THRESHOLD))
    print("%-8s %6s %8s %12s %9s %9s %10s %9s %9s"
          % ("시드", "조각", "이미지", "macroF1@0.80", "mAP", "AUC", "용락F1", "미검율", "과검율"))
    for r in rows:
        print("%-8d %6d %8d %12.4f %9.4f %9s %10.4f %9.4f %9.4f"
              % (r["seed"], r["folds"], r["n"], r["macro_f1"], r["map"],
                 ("%.4f" % r["auc"]) if r["auc"] else "-", r["burn_f1"], r["miss"], r["fpr"]))

    full = [r for r in rows if r["folds"] == 5]
    if len(full) < 2:
        print("\n5조각을 채운 시드가 %d개뿐이다 — 평균을 내지 않는다" % len(full))
        return
    def stat(key):
        v = np.array([r[key] for r in full], dtype=float)
        return v.mean(), v.std(ddof=1)
    print()
    print("%-16s %10s %10s" % ("지표", "평균", "표준편차"))
    for label, key in (("macro F1@0.80", "macro_f1"), ("mAP", "map"), ("이상탐지 AUC", "auc"),
                       ("용락 F1", "burn_f1"), ("미검율", "miss"), ("과검율", "fpr")):
        m, sd = stat(key)
        print("%-16s %10.4f %10.4f" % (label, m, sd))

    m, sd = stat("macro_f1")
    gap = m - args.target
    print()
    print("목표 %.2f 대비 — 평균 %.4f (%+.4f) · 시드 %d개" % (args.target, m, gap, len(full)))
    print("판정: %s" % ("✅ 초과" if gap > 0 else "❌ 미달 (%.4f 부족)" % -gap))
    if abs(gap) < sd:
        print("⚠️ 목표와의 차이(%.4f)가 시드 표준편차(%.4f)보다 작다 — 시드 운으로 갈리는 자리다"
              % (abs(gap), sd))
    print("실제 에폭: %s" % sorted({e for r in full for e in r["epochs"]}))

    print("\n클래스별 (시드 평균)")
    labels = sorted(full[0]["per_class"], key=lambda l: np.mean([r["per_class"][l]["f1"] for r in full]))
    for lab in labels:
        f1 = np.array([r["per_class"][lab]["f1"] for r in full])
        ap = np.array([r["per_class"][lab]["ap"] for r in full])
        print("  %-24s F1@0.80 %.4f ± %.4f   AP %.4f ± %.4f"
              % (lab, f1.mean(), f1.std(ddof=1), ap.mean(), ap.std(ddof=1)))


if __name__ == "__main__":
    main()
