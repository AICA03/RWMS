# -*- coding: utf-8 -*-
"""v23456 3×3(+1280 추가) 집계 — 런 폴더(또는 metrics.json 사본 폴더)에서 보고서 ⑪ 표 A·B 를 뽑는다.

사용: python3 analyze_v23456.py <runs_cls 또는 metrics 사본 루트>
입력: <루트>/v23456_11n_{RES}{str|rectS|rectL}_s{SEED}/metrics.json (eval_field_cls.py 출력)
출력: 표 A(조건별 시드 평균 ± σ · 전 지표 · 시드별 원값) · 표 B(동일 미검 고정 → 과검, 스윕 선형 보간)
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from pathlib import Path

CLS = ["crack", "porosity", "burnthrough", "overconvex", "missing", "offweld"]
MISS_TARGETS = [45, 50, 55, 60, 65, 70]


def load(root):
    runs = {}
    for p in sorted(Path(root).glob("v23456_11n_*/metrics.json")):
        m = re.match(r"v23456_11n_(\d+)(str|rectS|rectL)_s(\d+)$", p.parent.name)
        if not m:
            continue
        with open(str(p), encoding="utf-8") as f:
            runs.setdefault((m.group(2), m.group(1)), {})[m.group(3)] = json.load(f)
    return runs


def over_at_miss(d, target):
    pts = sorted((v["miss"], v["over"]) for v in d["sweep_defect_score"].values())
    for (m1, o1), (m2, o2) in zip(pts, pts[1:]):
        if m1 <= target <= m2:
            return o1 + (target - m1) / (m2 - m1) * (o2 - o1) if m2 != m1 else (o1 + o2) / 2
    return None


def main():
    runs = load(sys.argv[1])
    order = sorted(runs, key=lambda k: (["str", "rectS", "rectL"].index(k[0]), int(k[1])))
    comps = {(d["n_images"], d["n_good"], d["n_defect"]) for s in runs.values() for d in s.values()}
    print("val 구성(전 런 동일해야 함):", comps)

    print("\n[표 A] 조건 | n | 미검 | 과검 | 정확도 | macroF1 | " + " | ".join(CLS) + " | 부품 fn/fp")
    for key in order:
        ds = list(runs[key].values())

        def ms(f, nd=1):
            v = [f(d) for d in ds]
            return "%.*f ± %.*f" % (nd, sum(v) / len(v), nd, st.pstdev(v))

        cells = ["%s %s" % (key[0], key[1]), str(len(ds)),
                 ms(lambda d: d["argmax"]["miss"]), ms(lambda d: d["argmax"]["over"]),
                 ms(lambda d: d["argmax"]["image_accuracy"], 3), ms(lambda d: d["argmax"]["macro_f1_present"], 3)]
        for c in CLS:
            cells.append("%.3f" % (sum(d["argmax"]["per_class"][c]["f1"] for d in ds) / len(ds)))
        cells.append("%.1f / %.1f" % (sum(d["per_part"]["fn"] for d in ds) / len(ds),
                                      sum(d["per_part"]["fp"] for d in ds) / len(ds)))
        print(" | ".join(cells))
        print("   시드별 미검/과검/정확도: " + " · ".join(
            "s%s %d/%d/%.3f" % (s, d["argmax"]["miss"], d["argmax"]["over"], d["argmax"]["image_accuracy"])
            for s, d in sorted(runs[key].items())))

    print("\n[표 B] 동일 미검 고정 → 과검 (시드별 보간 후 평균; 범위 밖 시드는 제외하고 n 표기)")
    print("조건 | " + " | ".join(str(t) for t in MISS_TARGETS))
    for key in order:
        row = ["%s %s" % (key[0], key[1])]
        for t in MISS_TARGETS:
            vals = [over_at_miss(d, t) for d in runs[key].values()]
            ok = [v for v in vals if v is not None]
            if not ok:
                row.append("-")
            else:
                cell = "%.1f" % (sum(ok) / len(ok))
                if len(ok) != len(vals):
                    cell += "(n%d)" % len(ok)
                row.append(cell)
        print(" | ".join(row))


if __name__ == "__main__":
    main()
