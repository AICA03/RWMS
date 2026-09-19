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

# 두께는 3mm / 7mm 두 값뿐이고 클래스와 완벽히 결합돼 있다(09-20 실측).
# 두께를 알면 12클래스가 3종 그룹과 9종 그룹으로 완벽히 갈린다 — 새 정보가 없다는 뜻이고,
# 동시에 모델이 "얇은 판재처럼 보이는 외형"을 지름길로 쓸 수 있다는 뜻이다.
# 그룹을 넘는 혼동이 드물고 그룹 안 혼동이 지배적이면 그 지름길을 쓰고 있다는 신호다.
THIN_3MM = {"Burnthrough", "Excessive_Penetration", "Porosity_w_Excessive_Penetration"}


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

    # 두께 그룹 구조 — 우연 기대와 대조한다.
    # "그룹 안 혼동이 76%%다" 같은 절대값은 의미가 없다. 7mm 그룹이 9종이라
    # 아무렇게나 틀려도 그룹 안에 떨어질 확률이 원래 높기 때문이다.
    print()
    print("=" * 78)
    print("두께 그룹 구조 — 3mm 3종(용락·과용입·복합) 대 7mm 9종")
    print("두께는 값이 둘뿐이고 클래스와 완벽히 결합돼 있다. 메타데이터로 넣어도 새 정보가 없다.")
    print("=" * 78)
    size = total.sum(1)
    oi_all = ei_all = err_all = 0.0
    print("%-34s %7s %10s %10s %7s" % ("정답 클래스", "오분류", "그룹안 실제", "우연 기대", "배율"))
    for i, nm in enumerate(names):
        err = size[i] - total[i][i]
        if err == 0:
            continue
        same = nm in THIN_3MM
        oi = sum(total[i][j] for j in range(len(names)) if j != i and ((names[j] in THIN_3MM) == same))
        w_in = sum(size[j] for j in range(len(names)) if j != i and ((names[j] in THIN_3MM) == same))
        w_all = sum(size[j] for j in range(len(names)) if j != i)
        ei = err * w_in / w_all
        oi_all += oi; ei_all += ei; err_all += err
        r = (oi / err) / (ei / err) if ei > 0 else float("nan")
        tag = "  <-" if r >= 2.0 else ""
        print("%-34s %7d %9.1f%% %9.1f%% %6.2f배%s" % (nm, err, 100 * oi / err, 100 * ei / err, r, tag))
    print("-" * 78)
    ratio = (oi_all / err_all) / (ei_all / err_all) if ei_all else float("nan")
    print("전체 — 실제 %.1f%% · 우연 기대 %.1f%% · %.2f배" % (100 * oi_all / err_all, 100 * ei_all / err_all, ratio))
    print()
    print("읽는 법 — 전체 배율 %.2f 는 크지 않다. 그 대부분이 용락·과용입 두 클래스에서 온다(각 2.8~3.2배)." % ratio)
    print("  그리고 그 둘은 **같은 두께**이므로 두께로 구분할 수 없다. 물리적으로 같은 축(입열 과다)의")
    print("  정도 차이라 서로 헷갈리는 것이지, 두께 외형을 지름길로 쓴 결과라고 단정할 근거는 약하다.")
    print()
    print("정작 남는 구조적 위험은 따로 있다 — 용락·과용입·복합은 3mm 에서만, 나머지 9종은 7mm 에서만")
    print("  관측됐다. **현장에서 7mm 판재에 용락이 나면 모델이 본 적이 없는 조합이다.**")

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
