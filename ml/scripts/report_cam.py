"""CAM 집계 — 클래스마다 다른 곳을 보는가. 박스가 못 하던 위치 구분을 CAM 이 하는지 본다.

6차 실측 — 정답 박스 1,031장이 전부 이미지당 1개이고 중심이 x 0.488 ± 0.062 · y 0.366 ± 0.070
한 곳에 몰려 있다. 클래스가 달라도 같은 자리다. 그래서 검출은 "비드에 결함이 있다"까지만 말한다.

CAM 이 클래스마다 다른 위치·다른 퍼짐을 보이면, 라벨을 하나도 더 만들지 않고 위치 정보를 얻는다.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

BOX_CX, BOX_CX_SD = 0.488, 0.062   # 6차 실측 (정답 박스 158개)
BOX_CY, BOX_CY_SD = 0.366, 0.070


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cam-dir", default="/data/runs/stage3/cam")
    parser.add_argument("--glob", default="kfold5-f*.json")
    args = parser.parse_args()

    files = sorted(Path(args.cam_dir).glob(args.glob))
    if not files:
        raise SystemExit("CAM 결과가 없다: %s/%s" % (args.cam_dir, args.glob))
    docs = [json.loads(f.read_text(encoding="utf-8")) for f in files]

    # fold 별 클래스 통계를 표본수로 가중 평균한다
    agg = {}
    for d in docs:
        for c, v in d["per_class"].items():
            a = agg.setdefault(c, {"n": 0})
            a["n"] += v["n"]
            for k in ("peak_x", "peak_y", "cx", "cy", "spread_x", "spread_y", "conc10"):
                a.setdefault(k, []).append((v[k][0], v[k][1], v["n"]))

    def wmean(triples):
        w = np.array([t[2] for t in triples], dtype=float)
        m = np.array([t[0] for t in triples], dtype=float)
        s = np.array([t[1] for t in triples], dtype=float)
        mu = float((m * w).sum() / w.sum())
        # 전체 분산 = 조각내 분산 + 조각간 분산
        var = float(((s ** 2 + (m - mu) ** 2) * w).sum() / w.sum())
        return mu, var ** 0.5

    print("=" * 84)
    print("CAM 위치 통계 — %d조각 합산 (학습 0회 · 새 라벨 0개)" % len(docs))
    print("특징맵 %s · 입력 %s %s" % (docs[0]["feature_map"], docs[0]["imgsz"], docs[0]["resize_mode"]))
    print("=" * 84)
    print("%-34s %6s %13s %13s %13s %8s" % ("클래스", "장수", "무게중심 x", "무게중심 y", "퍼짐 x/y", "집중도"))
    rowsum = {}
    for c in sorted(agg, key=lambda c: wmean(agg[c]["cx"])[0]):
        a = agg[c]
        cx, cxs = wmean(a["cx"]); cy, cys = wmean(a["cy"])
        sx, _ = wmean(a["spread_x"]); sy, _ = wmean(a["spread_y"])
        cc, _ = wmean(a["conc10"])
        rowsum[c] = (cx, cy, sx, sy, cc, a["n"])
        print("%-34s %6d %6.3f±%.3f %6.3f±%.3f %6.3f/%.3f %8.3f" % (c, a["n"], cx, cxs, cy, cys, sx, sy, cc))

    cxs = np.array([v[0] for v in rowsum.values()])
    cys = np.array([v[1] for v in rowsum.values()])
    print()
    print("=" * 84)
    print("박스와의 대조 — 클래스마다 다른 곳을 보는가")
    print("=" * 84)
    print("%-22s %-24s %-24s" % ("", "정답 박스 중심 (6차)", "CAM 무게중심 (이번)"))
    print("%-22s %-24s %-24s" % ("클래스 간 x 표준편차", "%.4f" % BOX_CX_SD, "%.4f" % cxs.std(ddof=0)))
    print("%-22s %-24s %-24s" % ("클래스 간 y 표준편차", "%.4f" % BOX_CY_SD, "%.4f" % cys.std(ddof=0)))
    print("%-22s %-24s %-24s" % ("x 범위", "0.45~0.60 (6차 기록)", "%.3f~%.3f" % (cxs.min(), cxs.max())))
    print("%-22s %-24s %-24s" % ("y 범위", "-", "%.3f~%.3f" % (cys.min(), cys.max())))
    print()
    ratio_x = cxs.std(ddof=0) / BOX_CX_SD
    ratio_y = cys.std(ddof=0) / BOX_CY_SD
    print("클래스 간 퍼짐이 박스 대비 x %.2f배 · y %.2f배" % (ratio_x, ratio_y))
    print()
    print("이 표만으로 '위치를 못 준다'고 읽으면 안 된다. 클래스 **평균** 위치가 몰리는 것은")
    print("결함이 실제로 비드 중앙에 있기 때문이고, 박스도 같은 이유로 몰려 있었다.")
    print("박스의 진짜 문제는 클래스 간 구분이 아니라 **이미지 안에서 아무 데도 안 짚는 것**이었다.")
    print("그건 결함마다 박스가 쳐진 238장으로만 검증할 수 있다 — src/cam_hit.py 를 쓴다.")
    print()
    # 7x7 격자에서 상위 10%는 약 5셀이다. 완전히 균일하면 0.102 가 나온다 — 그게 바닥이다.
    uniform = 0.1
    vals = np.array([v[4] for v in rowsum.values()])
    print("집중도(상위 10%% 셀이 가진 에너지 비율). 균일하면 %.3f 가 바닥이다." % uniform)
    print("절대값이 아니라 **클래스 사이 상대 순서**로 읽는다 — 아래쪽일수록 넓게 본다.")
    for c, v in sorted(rowsum.items(), key=lambda x: x[1][4]):
        tag = "  <- 가장 넓게 본다" if v[4] <= vals.min() + 1e-9 else (
              "  <- 가장 좁게 본다" if v[4] >= vals.max() - 1e-9 else "")
        print("    %-34s %.3f  (균일 대비 %.1f배)%s" % (c, v[4], v[4] / uniform, tag))


if __name__ == "__main__":
    main()
