"""취약 클래스가 무엇과 혼동되는지 본다. 학습 0회 — 저장된 혼동행렬과 예측 원본만 읽는다.

5-fold 합산 기준 취약 클래스는 용락(Burnthrough)·변형(Warping)이다.
"무엇을 놓치나"(재현율)와 "무엇으로 잘못 부르나"(혼동 상대)를 나눠 본다.

    python scripts/analyze_confusion.py --runs /data/runs/fp_output --prefix kfold5-f
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

TARGETS = ["Burnthrough", "Warping"]


def load_cm(path: Path):
    with open(path, encoding="utf-8", newline="") as f:
        header = f.readline().lstrip("#").strip().split(",")
        rows = [[int(x) for x in r] for r in csv.reader(f) if r]
    return header, np.array(rows)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", default="/data/runs/fp_output")
    parser.add_argument("--prefix", default="kfold5-f")
    parser.add_argument("--folds", type=int, default=5)
    args = parser.parse_args()

    runs = Path(args.runs)
    total, names = None, None
    for k in range(args.folds):
        p = runs / ("%s%d" % (args.prefix, k)) / "seed42" / "confusion_matrix.csv"
        if not p.exists():
            continue
        names, cm = load_cm(p)
        total = cm if total is None else total + cm

    print("=" * 78)
    print("혼동행렬 합산 (5 fold · 학습 0회) — 행=정답, 열=예측")
    print("=" * 78)
    for t in TARGETS:
        i = names.index(t)
        row, n = total[i], total[i].sum()
        print()
        print("### 정답이 %s 인 %d장을 무엇으로 불렀나" % (t, n))
        for j in np.argsort(row)[::-1]:
            if row[j] == 0:
                continue
            mark = "  <- 정답" if j == i else ""
            print("    %-34s %5d  (%5.1f%%)%s" % (names[j], row[j], 100 * row[j] / n, mark))
        col, m = total[:, i], total[:, i].sum()
        print("  반대 방향 — %s 라고 부른 %d장의 실제 정답" % (t, m))
        for j in np.argsort(col)[::-1][:4]:
            if col[j] == 0:
                continue
            print("    %-34s %5d  (%5.1f%%)%s" % (names[j], col[j], 100 * col[j] / m, "  <- 정답" if j == i else ""))

    # 다중 라벨 점수로 본다 — 놓친 장면에서 어느 라벨이 가장 높았나
    print()
    print("=" * 78)
    print("놓친 장면에서 모델이 대신 높게 본 라벨 (임계값 0.80 기준)")
    print("=" * 78)
    zs = [np.load(runs / ("%s%d" % (args.prefix, k)) / "seed42" / "scores.npz", allow_pickle=True)
          for k in range(args.folds) if (runs / ("%s%d" % (args.prefix, k)) / "seed42" / "scores.npz").exists()]
    labels = list(zs[0]["labels"])
    sc = np.concatenate([z["scores"] for z in zs])
    tr = np.concatenate([z["truth"] for z in zs])
    for t in TARGETS:
        i = labels.index(t)
        pos = tr[:, i] == 1
        missed = pos & (sc[:, i] < 0.8)
        print()
        print("### %s — 정답 %d장 중 임계값 0.80 미달 %d장 (미검출률 %.3f)"
              % (t, pos.sum(), missed.sum(), missed.sum() / max(pos.sum(), 1)))
        if missed.sum() == 0:
            continue
        sub = sc[missed]
        other = np.delete(np.arange(len(labels)), i)
        top = other[sub[:, other].argmax(1)]
        vals, cnts = np.unique(top, return_counts=True)
        print("    놓쳤을 때 가장 높게 본 다른 라벨:")
        for v, c in sorted(zip(vals, cnts), key=lambda x: -x[1])[:5]:
            mean_score = sub[top == v][:, v].mean()
            print("      %-34s %4d장 (%4.1f%%)  평균 점수 %.3f" % (labels[v], c, 100 * c / missed.sum(), mean_score))
        print("    이때 %s 자신의 평균 점수: %.3f" % (t, sub[:, i].mean()))


if __name__ == "__main__":
    main()
