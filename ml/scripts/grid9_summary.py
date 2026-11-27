"""1차 9클래스 전수조사를 집계한다 — 조건별 합산 지표, 순위, 짝 비교.

합산이 맞는 추정량이다. 희귀 클래스는 조각당 평가 세션이 1~2개뿐이라 조각별 지표를
평균하면 왜곡된다(13차). 각 조각은 자기를 학습하지 않은 모델이 예측했으므로 이어 붙일 수 있다.

승자 규칙 — 합산 macro F1@0.80 최고값 (2026-09-25 사용자 결정: 동률이면 F1 기준).

사용:
    python scripts/grid9_summary.py                # 표 전체
    python scripts/grid9_summary.py --winner       # 승자 id 한 줄만 (스크립트용)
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


def macro_f1(scores: np.ndarray, truth: np.ndarray) -> float:
    out = []
    for j in range(scores.shape[1]):
        y = truth[:, j]
        pred = (scores[:, j] >= THRESHOLD).astype(np.int8)
        tp = int(((pred == 1) & (y == 1)).sum())
        fp = int(((pred == 1) & (y == 0)).sum())
        fn = int(((pred == 0) & (y == 1)).sum())
        out.append(2 * tp / max(2 * tp + fp + fn, 1))
    return float(np.mean(out))


def epochs_of(seed_dir: str):
    """실제로 돈 에폭 수. metrics.json 의 기록에 의존하지 않고 results.csv 를 직접 센다
    — epochs_ran 은 나중에 추가한 항목이라 먼저 돈 런에는 없다."""
    path = os.path.join(seed_dir, "results.csv")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return sum(1 for _ in f) - 1


def load(condition: str, checkpoint: str = "best") -> dict:
    """한 조건의 5조각을 모아 합산 지표와 조각별 지표를 낸다."""
    sub = "" if checkpoint == "best" else "/eval_%s" % checkpoint
    folds = {}
    for path in sorted(glob.glob("%s/%s-f*/seed42%s/scores.npz" % (RUNS, condition, sub))):
        eval_dir = os.path.dirname(path)
        seed_dir = eval_dir if checkpoint == "best" else os.path.dirname(eval_dir)
        fold = int(os.path.basename(os.path.dirname(seed_dir)).rsplit("-f", 1)[1])
        data = np.load(path, allow_pickle=True)
        metrics_path = os.path.join(eval_dir, "metrics.json")
        meta = json.load(open(metrics_path, encoding="utf-8")) if os.path.exists(metrics_path) else {}
        folds[fold] = {
            "scores": data["scores"],
            "truth": data["truth"],
            "labels": [str(x) for x in data["labels"]],
            "auc": (meta.get("metrics") or {}).get("roc_auc_binary"),
            "epochs_ran": epochs_of(seed_dir),
            "gflops": (meta.get("cost") or {}).get("gflops"),
        }
    if not folds:
        return {}
    scores = np.concatenate([folds[k]["scores"] for k in sorted(folds)])
    truth = np.concatenate([folds[k]["truth"] for k in sorted(folds)])
    labels = folds[min(folds)]["labels"]
    per_class = {}
    for j, lab in enumerate(labels):
        y = truth[:, j]
        pred = (scores[:, j] >= THRESHOLD).astype(np.int8)
        tp = int(((pred == 1) & (y == 1)).sum())
        fp = int(((pred == 1) & (y == 0)).sum())
        fn = int(((pred == 0) & (y == 1)).sum())
        per_class[lab] = {
            "support": int(y.sum()),
            "f1": 2 * tp / max(2 * tp + fp + fn, 1),
            "ap": average_precision(y, scores[:, j]),
        }
    aucs = [folds[k]["auc"] for k in sorted(folds) if folds[k]["auc"] is not None]
    epochs = [folds[k]["epochs_ran"] for k in sorted(folds) if folds[k]["epochs_ran"]]
    return {
        "condition": condition,
        "n_folds": len(folds),
        "n_images": len(scores),
        "macro_f1": float(np.mean([v["f1"] for v in per_class.values()])),
        "map": float(np.mean([v["ap"] for v in per_class.values()])),
        "auc_mean": float(np.mean(aucs)) if aucs else None,
        "per_class": per_class,
        "per_fold_f1": {k: macro_f1(folds[k]["scores"], folds[k]["truth"]) for k in sorted(folds)},
        "epochs": epochs,
        "gflops": folds[min(folds)]["gflops"],
    }


def conditions() -> list:
    found = set()
    for path in glob.glob("%s/g9-v*-f*/seed42/scores.npz" % RUNS):
        found.add(os.path.basename(os.path.dirname(os.path.dirname(path))).rsplit("-f", 1)[0])
    return sorted(found)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--winner", action="store_true", help="승자 조건 id 만 한 줄로 출력한다")
    parser.add_argument("--checkpoint", default="best", choices=["best", "last"],
                        help="best 는 fitness 가 고른 에폭, last 는 마지막 에폭. "
                             "fitness=(top1+top5)/2 인데 11클래스에서 top5 가 포화라 "
                             "선택이 흔들린다 — last 는 그 선택을 없앤 값이다")
    args = parser.parse_args()

    rows = [load(c, args.checkpoint) for c in conditions()]
    rows = [r for r in rows if r]
    if not rows:
        raise SystemExit("결과가 없다")
    full = [r for r in rows if r["n_folds"] == 5]
    ranked = sorted(full or rows, key=lambda r: -r["macro_f1"])

    if args.winner:
        print(ranked[0]["condition"])
        return

    print("1차 — 9클래스 버전 x 스케일 전수조사 (변형 제외 · 480x224 native · 시드 42)")
    print("체크포인트: %s · 조건 %d개 중 5조각 완료 %d개\n" % (args.checkpoint, len(rows), len(full)))
    print("%-10s %6s %10s %8s %8s %9s %9s %8s %10s"
          % ("조건", "조각", "macroF1", "mAP", "AUC", "용락F1", "과용입F1", "에폭", "GFLOPs"))
    for r in ranked:
        pc = r["per_class"]
        print("%-10s %6d %10.4f %8.4f %8s %9.4f %9.4f %8s %10s" % (
            r["condition"].replace("g9-", ""), r["n_folds"], r["macro_f1"], r["map"],
            ("%.4f" % r["auc_mean"]) if r["auc_mean"] else "-",
            pc.get("Burnthrough", {}).get("f1", float("nan")),
            pc.get("Excessive_Penetration", {}).get("f1", float("nan")),
            ("%d~%d" % (min(r["epochs"]), max(r["epochs"]))) if r["epochs"] else "-",
            r["gflops"]))

    best = ranked[0]
    print("\n승자 — %s (합산 macro F1@0.80 %.4f · 이미지 %d장)"
          % (best["condition"], best["macro_f1"], best["n_images"]))
    print("규칙: 합산 macro F1@0.80 최고값 (동률이면 F1 기준 — 2026-09-25 결정)\n")

    print("짝 비교 — 승자 대비 (같은 5조각 · 판정은 `평균차이 > 0.015` 그리고 `부호 5/5`)")
    print("%-10s %12s %10s %8s %10s" % ("조건", "평균차이", "표준오차", "부호", "판정"))
    for r in ranked[1:]:
        common = sorted(set(best["per_fold_f1"]) & set(r["per_fold_f1"]))
        if not common:
            continue
        diff = np.array([best["per_fold_f1"][k] - r["per_fold_f1"][k] for k in common])
        se = diff.std(ddof=1) / np.sqrt(len(diff)) if len(diff) > 1 else float("nan")
        same = int((diff > 0).sum())
        verdict = "승자 우세" if (diff.mean() > 0.015 and same == len(diff)) else "동률"
        print("%-10s %12.4f %10.4f %8s %10s"
              % (r["condition"].replace("g9-", ""), diff.mean(), se, "%d/%d" % (same, len(diff)), verdict))

    print("\n승자 클래스별 (합산)")
    for lab, v in sorted(best["per_class"].items(), key=lambda kv: kv[1]["f1"]):
        print("  %-24s n=%5d  AP=%.4f  F1@0.80=%.4f" % (lab, v["support"], v["ap"], v["f1"]))


if __name__ == "__main__":
    main()
