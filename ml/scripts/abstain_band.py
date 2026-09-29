"""판정 보류 구간(abstain band) 표. 학습 0회, 예측 원본(scores.npz)에서 계산한다.

무엇을 재는가
    지금은 임계값 하나로 결함/정상을 가른다. 여기서는 기준선을 **두 개** 놓는다.
        상단 hi 이상            → 「결함」 확정
        하단 hi-w 미만          → 「정상」
        그 사이(보류 구간)      → 「판정 보류 — 육안 확인」
    보류는 틀린 판정이 아니라 사람에게 넘기는 것이므로, 미검도 과검도 아니다.

왜 단일 임계값보다 나을 수 있는가 — 비교 대상이 둘이라는 점이 중요하다
    · 같은 상단(hi)의 단일 임계값과 비교하면 **미검이 줄고 과검은 그대로**다
      (원래 정상으로 나갔을 결함 중 일부가 보류로 간다)
    · 같은 하단(hi-w)의 단일 임계값과 비교하면 **과검이 줄고 미검은 그대로**다
      (원래 결함이라 불렀을 정상 중 일부가 보류로 간다)
    대가는 **보류 건수 = 사람이 한 번 더 봐야 하는 장수**다. 그래서 이 표는
    「미검 · 과검 · 사람 부담」 세 축의 교환을 보여 준다.

용어
    미검 — 결함 이미지인데 「정상」으로 나간 것 (보류는 미검이 아니다)
    과검 — 정상 이미지인데 「결함」으로 확정된 것 (보류는 과검이 아니다)

사용: python scripts/abstain_band.py hp1 [--seeds 42,1337,2026] [--widths 0.1,0.2,0.3]
"""

from __future__ import annotations

import argparse
import glob

import numpy as np

RUNS = "/data/runs/fp_output"
UPPER = [0.50, 0.60, 0.70, 0.80, 0.90]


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


def band(scores, truth, hi: float, w: float):
    """상단 hi · 폭 w 의 3분 판정. w=0 이면 단일 임계값과 같다."""
    lo = hi - w
    defect = truth.sum(1) > 0
    flagged = (scores >= hi).any(1)              # 「결함」 확정
    near = (scores >= lo).any(1)                 # 하단은 넘었다
    hold = near & ~flagged                       # 「판정 보류」
    normal = ~near                               # 「정상」

    return {
        "miss": int((defect & normal).sum()),            # 결함인데 정상으로 나갔다
        "over": int((~defect & flagged).sum()),          # 정상인데 결함으로 확정됐다
        "hold": int(hold.sum()),
        "hold_defect": int((defect & hold).sum()),       # 보류 중 실제 결함
        "hold_good": int((~defect & hold).sum()),        # 보류 중 실제 정상
        "n": len(truth),
        "n_def": int(defect.sum()),
        "n_good": int((~defect).sum()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix")
    parser.add_argument("--seeds", default="42,1337,2026")
    parser.add_argument("--checkpoint", default="last", choices=["best", "last"])
    parser.add_argument("--widths", default="0.05,0.10,0.20,0.30",
                        help="보류 구간 폭 목록. 쉼표로 구분")
    parser.add_argument("--upper", default=None, help="상단 임계값 목록. 비우면 0.50~0.90")
    args = parser.parse_args()

    widths = [float(x) for x in args.widths.split(",")]
    uppers = [float(x) for x in args.upper.split(",")] if args.upper else list(UPPER)

    seeds = [int(x) for x in args.seeds.split(",")]
    runs = [(s, pool(args.prefix, s, args.checkpoint)) for s in seeds]
    runs = [(s, r) for s, r in runs if r and r[3] == 5]
    if not runs:
        raise SystemExit("5조각을 채운 시드가 없다: %s" % args.prefix)

    first = runs[0][1]
    print("판정 보류 구간 — %s · %s.pt · 시드 %s (각 5조각 합산)"
          % (args.prefix, args.checkpoint, [s for s, _ in runs]))
    print("평가 %d장 = 결함 %d + 정상 %d\n" % (len(first[1]), int((first[1].sum(1) > 0).sum()),
                                           int((first[1].sum(1) == 0).sum())))

    def avg(hi, w, key):
        return float(np.mean([band(r[0], r[1], hi, w)[key] for _, r in runs]))

    print("① 보류 구간을 두었을 때 (시드 평균 · 건수)")
    print("%-6s %-6s %8s %8s %8s %10s %10s %9s"
          % ("상단", "폭", "미검", "과검", "보류", "보류중결함", "보류중정상", "보류비율"))
    for hi in uppers:
        print("%-6.2f %-6s %8.0f %8.0f %8s %10s %10s %9s"
              % (hi, "0(단일)", avg(hi, 0.0, "miss"), avg(hi, 0.0, "over"), "-", "-", "-", "-"))
        for w in widths:
            n = avg(hi, w, "n")
            print("%-6s %-6.2f %8.0f %8.0f %8.0f %10.0f %10.0f %8.1f%%"
                  % ("", w, avg(hi, w, "miss"), avg(hi, w, "over"), avg(hi, w, "hold"),
                     avg(hi, w, "hold_defect"), avg(hi, w, "hold_good"),
                     100 * avg(hi, w, "hold") / n))

    print("\n② 두 단일 임계값과의 비교 — 보류 구간이 무엇을 사는가")
    print("   같은 상단과 비교하면 미검이 줄고, 같은 하단과 비교하면 과검이 준다. 대가는 보류 건수다.")
    print("   ⚠️ 항등식 — 보류 건수 = (줄어든 미검) + (줄어든 과검) 이다. 보류로 넘긴 1장이 정확히")
    print("      오류 1건을 없앤다. 그래서 결정은 「오류 1건을 사람 확인 1건과 바꿀 것인가」로 환원된다.")
    print("%-14s %13s %13s %10s %12s"
          % ("보류 구간", "미검↓(vs 상단)", "과검↓(vs 하단)", "보류 건수", "미검:과검"))
    for hi in uppers:
        for w in widths:
            lo = round(hi - w, 4)
            if lo <= 0:
                continue
            d_miss = avg(hi, 0.0, "miss") - avg(hi, w, "miss")      # vs 단일 hi
            d_over = avg(lo, 0.0, "over") - avg(hi, w, "over")      # vs 단일 lo
            hold = avg(hi, w, "hold")
            split = ("%.1f : 1" % (d_miss / d_over)) if d_over > 0 else "-"
            print("%-14s %13.0f %13.0f %10.0f %12s"
                  % ("[%.2f, %.2f)" % (lo, hi), d_miss, d_over, hold, split))

    print("\n③ 미검을 0 에 가깝게 만드는 조합 (미검 낮은 순 10개)")
    rows = []
    for hi in uppers:
        for w in widths:
            if hi - w <= 0:
                continue
            rows.append((avg(hi, w, "miss"), avg(hi, w, "over"), avg(hi, w, "hold"), hi, w))
    rows.sort()
    print("%-14s %8s %8s %8s" % ("보류 구간", "미검", "과검", "보류"))
    for miss, over, hold, hi, w in rows[:10]:
        print("%-14s %8.0f %8.0f %8.0f" % ("[%.2f, %.2f)" % (hi - w, hi), miss, over, hold))

    print("\n**이 표는 선택을 대신하지 않는다.** 보류 1건의 비용(사람이 한 번 더 보는 값)과")
    print("미검 1건의 비용을 팀이 정하면 조합이 한 개로 좁혀진다. 비용비 k 와 같은 성질의 결정이다.")


if __name__ == "__main__":
    main()
