"""3차 실험 — 임계값 0.20~0.90 스윕. 학습 0회, 예측 원본(scores.npz)에서 계산한다.

노션 아카이빙 9/23 「3차 실험」 조건
    임계값 0.20-0.90 에서 지표 확인 · 미검·과검을 포함한 각종 성능지표 비교 ·
    정상 클래스에 대한 내용 포함

용어
    미검(미검출) — 결함 이미지인데 어느 라벨도 임계값을 못 넘어 "정상"으로 나간 것
    과검(과검출) — 정상 이미지인데 어떤 라벨이 임계값을 넘어 "결함"으로 나간 것
    교환비 — 임계값을 한 칸 내려 미검 1건을 줄이는 데 내주는 과검 건수

사용: python scripts/threshold_sweep.py hp1 [--seeds 42] [--checkpoint last]
"""

from __future__ import annotations

import argparse
import glob
import json

import numpy as np

RUNS = "/data/runs/fp_output"
GRID = [0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90]


def parse_grid(spec: str) -> list:
    """`시작,끝,간격` 을 임계값 목록으로. 부동소수 오차가 표에 새지 않게 소수 둘째로 맞춘다."""
    start, stop, step = (float(x) for x in spec.split(","))
    n = int(round((stop - start) / step))
    return [round(start + i * step, 4) for i in range(n + 1)]


def pool(prefix: str, seed: int, checkpoint: str):
    sub = "" if checkpoint == "best" else "/eval_%s" % checkpoint
    scores, truth, labels = [], [], None
    for path in sorted(glob.glob("%s/%s-f*/seed%d%s/scores.npz" % (RUNS, prefix, seed, sub))):
        data = np.load(path, allow_pickle=True)
        scores.append(data["scores"])
        truth.append(data["truth"])
        labels = [str(x) for x in data["labels"]]
    if not scores:
        return None
    return np.concatenate(scores), np.concatenate(truth), labels, len(scores)


def at(scores, truth, labels, th):
    pred = (scores >= th).astype(np.int8)
    per_class = {}
    for j, lab in enumerate(labels):
        y = truth[:, j]
        p = pred[:, j]
        tp = int(((p == 1) & (y == 1)).sum())
        fp = int(((p == 1) & (y == 0)).sum())
        fn = int(((p == 0) & (y == 1)).sum())
        per_class[lab] = 2 * tp / max(2 * tp + fp + fn, 1)
    tp = int(((pred == 1) & (truth == 1)).sum())
    fp = int(((pred == 1) & (truth == 0)).sum())
    fn = int(((pred == 0) & (truth == 1)).sum())
    defect = truth.sum(1) > 0
    flagged = pred.any(1)
    miss = int((defect & ~flagged).sum())
    over = int(((~defect) & flagged).sum())
    n_def, n_good = int(defect.sum()), int((~defect).sum())
    return {
        "macro_f1": float(np.mean(list(per_class.values()))),
        "micro_f1": 2 * tp / max(2 * tp + fp + fn, 1),
        "per_class": per_class,
        "miss": miss, "miss_rate": miss / max(n_def, 1),
        "over": over, "over_rate": over / max(n_good, 1),
        # 결함/정상 두 갈래 판정의 정확도 — mAP·macro F1 어디에도 안 드러나는 값이다
        "binary_acc": (int((defect & flagged).sum()) + int(((~defect) & ~flagged).sum())) / len(truth),
        "n_def": n_def, "n_good": n_good,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix")
    parser.add_argument("--seeds", default="42")
    parser.add_argument("--checkpoint", default="last", choices=["best", "last"])
    parser.add_argument("--grid", default=None,
                        help="`시작,끝,간격` (예: 0.01,0.30,0.01). 비우면 0.20~0.90 을 0.10 간격으로")
    parser.add_argument("--reference", type=float, default=0.80,
                        help="누적 교환비의 기준 임계값. 현행 운용값이 기본")
    args = parser.parse_args()
    grid = parse_grid(args.grid) if args.grid else list(GRID)

    seeds = [int(x) for x in args.seeds.split(",")]
    runs = [(s, pool(args.prefix, s, args.checkpoint)) for s in seeds]
    runs = [(s, r) for s, r in runs if r and r[3] == 5]
    if not runs:
        raise SystemExit("5조각을 채운 시드가 없다: %s" % args.prefix)

    print("3차 — 임계값 스윕 · %s · %s.pt · 시드 %s (5조각 합산)"
          % (args.prefix, args.checkpoint, [s for s, _ in runs]))
    scores, truth, labels, _ = runs[0][1]
    print("평가 %d장 = 결함 %d + 정상 %d · 라벨 %d종\n"
          % (len(truth), int((truth.sum(1) > 0).sum()), int((truth.sum(1) == 0).sum()), len(labels)))

    if args.reference not in grid:
        grid = sorted(set(grid + [args.reference]))
    table = {}
    for th in grid:
        vals = [at(*runs[i][1][:3], th) for i in range(len(runs))]
        table[th] = vals

    def avg(th, key):
        return float(np.mean([v[key] for v in table[th]]))

    print("%-7s %12s %11s %14s %14s %12s"
          % ("임계값", "macroF1", "microF1", "미검(건/율)", "과검(건/율)", "2분류정확도"))
    for th in grid:
        mark = " ←기준" if abs(th - args.reference) < 1e-9 else ""
        print("%-7.2f %12.4f %11.4f %7.0f / %.4f %7.0f / %.4f %12.4f%s"
              % (th, avg(th, "macro_f1"), avg(th, "micro_f1"),
                 avg(th, "miss"), avg(th, "miss_rate"),
                 avg(th, "over"), avg(th, "over_rate"), avg(th, "binary_acc"), mark))

    best_f1 = max(grid, key=lambda t: avg(t, "macro_f1"))
    best_acc = max(grid, key=lambda t: avg(t, "binary_acc"))
    span = avg(best_f1, "macro_f1") - min(avg(t, "macro_f1") for t in grid)
    print("\nmacro F1 최고 임계값 %.2f (%.4f) · 2분류 정확도 최고 %.2f (%.4f)"
          % (best_f1, avg(best_f1, "macro_f1"), best_acc, avg(best_acc, "binary_acc")))
    print("macro F1 의 전 구간 폭 %.4f — 이 폭이 작으면 **임계값은 목표 지표로 고를 수 없다**" % span)

    print("\n교환비 — 임계값을 한 칸 내려 미검 1건을 줄이는 데 내주는 과검")
    print("%-16s %10s %10s %10s" % ("구간", "미검 감소", "과검 증가", "교환비"))
    for hi, lo in zip(grid[1:][::-1], grid[:-1][::-1]):
        d_miss = avg(hi, "miss") - avg(lo, "miss")
        d_over = avg(lo, "over") - avg(hi, "over")
        ratio = ("%.1f : 1" % (d_over / d_miss)) if d_miss > 0 else "-"
        print("%-16s %10.0f %10.0f %10s" % ("%.2f → %.2f" % (hi, lo), d_miss, d_over, ratio))

    ref = args.reference
    print("\n누적 교환비 — 기준 %.2f 에서 그 임계값까지 내렸을 때" % ref)
    print("%-8s %10s %10s %12s" % ("임계값", "미검 감소", "과검 증가", "과검/미검"))
    for th in [t for t in grid if t < ref]:
        d_miss = avg(ref, "miss") - avg(th, "miss")
        d_over = avg(th, "over") - avg(ref, "over")
        ratio = ("%.2f" % (d_over / d_miss)) if d_miss > 0 else "-"
        print("%-8.2f %10.0f %10.0f %12s" % (th, d_miss, d_over, ratio))

    print("\n클래스별 F1 (임계값별 · 시드 평균)")
    # 0.01 간격이면 열이 너무 많다. 최대 10열만 고르게 뽑아 보인다
    show = grid if len(grid) <= 10 else [grid[i] for i in range(0, len(grid), max(1, len(grid) // 9))]
    print("  %-24s" % "클래스" + "".join("%8.2f" % t for t in show))
    order = sorted(labels, key=lambda l: np.mean([v["per_class"][l] for v in table[ref]]))
    for lab in order:
        row = "".join("%8.4f" % float(np.mean([v["per_class"][lab] for v in table[t]])) for t in show)
        print("  %-24s%s" % (lab, row))

    print("\n정상(Good) 쪽 — mAP·macro F1 어디에도 드러나지 않는 값이다")
    print("  정상 이미지 %d장. 과검율은 위 표의 «과검» 열이다." % table[ref][0]["n_good"])
    print("  임계값을 내리면 결함을 덜 놓치는 대신 정상을 결함이라 부르는 일이 늘어난다.")
    print("  **어느 쪽이 비싼지는 지표가 아니라 운영이 정한다** — 이 표는 그 선택을 위한 것이다.")


if __name__ == "__main__":
    main()
