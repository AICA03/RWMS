# -*- coding: utf-8 -*-
"""부품 그룹핑 분할 간격 스캔 — 패키지별로 간격 후보마다 5장 그룹·조각·덩어리 수를 센다 (읽기 전용).

  python grouping_gap_scan.py <차수 폴더> <라벨 CSV> <package=원본폴더,...>
  예: python grouping_gap_scan.py C:/data/field_20261111 labels_final_1111_1494.csv \
          iphone13_RH_dh_1111=iphone13_RH_dh,iphone13pro_LH_sw_1111=iphone13pro_LH_sw

part_grouping_<날짜>.py 를 만들기 전에 돌려 GAP_BY_PKG 를 정한다. 같은 촬영자·기기라도 차수마다 최적 간격이
달랐다(sw: 7·8차 12s → 9차 20s → 10·11차 15s). 5장 그룹이 가장 많은 간격을 고르고, 같으면 조각·덩어리가
적은 쪽을 고른다. 그룹핑 로직은 part_grouping 스크립트의 group_line 과 같다.
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT, LABELS = sys.argv[1], sys.argv[2]
ORIG = dict(kv.split("=") for kv in sys.argv[3].split(","))
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")
GAPS = (6, 8, 10, 12, 15, 18, 20, 25, 30)


def phototime(path):
    ex = Image.open(path)._getexif() or {}
    v = ex.get(36867) or ex.get(306)
    return datetime.strptime(v, "%Y:%m:%d %H:%M:%S") if v else None


def usable(p):
    return p["label"] not in NOT_USABLE


def group_line(line, split_gap):
    groups = [[line[0]]]
    for a, b in zip(line, line[1:]):
        if (b["t"] - a["t"]).total_seconds() >= split_gap:
            groups.append([])
        groups[-1].append(b)
    final = []
    for g in groups:
        n = sum(1 for p in g if usable(p))
        if n > 5 and n % 5 == 0:
            k = n // 5
            gaps = sorted(range(1, len(g)), key=lambda i: (g[i]["t"] - g[i - 1]["t"]).total_seconds(), reverse=True)
            cuts = sorted(gaps[:k - 1])
            parts, prev = [], 0
            for c in cuts + [len(g)]:
                parts.append(g[prev:c]); prev = c
            if all(sum(1 for p in part if usable(p)) == 5 for part in parts):
                final.extend(parts); continue
        final.append(g)
    return final


rows = list(csv.DictReader(open(os.path.join(ROOT, LABELS), encoding="utf-8-sig")))
for pkg, orig in ORIG.items():
    sub = sorted((r for r in rows if r["package"] == pkg), key=lambda r: r["file"])
    seq = [{"id": int(r["id"]), "file": r["file"], "label": r["label"],
            "t": phototime(os.path.join(ROOT, orig, r["file"]))} for r in sub]
    no_exif = [p["file"] for p in seq if p["t"] is None]
    for i, p in enumerate(seq):
        if p["t"] is None:   # EXIF 없음 → 앞 컷 +1초 (그룹핑 스크립트와 같은 규칙)
            p["t"] = seq[i - 1]["t"] + timedelta(seconds=1)
    inv = sum(1 for a, b in zip(seq, seq[1:]) if b["t"] < a["t"])
    n_use = sum(usable(p) for p in seq)
    d = [(b["t"] - a["t"]).total_seconds() for a, b in zip(seq, seq[1:])]
    hist = Counter(min(int(x), 40) for x in d)
    print(f"\n== {pkg}: {len(seq)}장 · 실사용 {n_use} (÷5 = {n_use/5:.1f}) · EXIF 없음 {no_exif} · 시각 역전 {inv}")
    print(f"   촬영 {seq[0]['t'].strftime('%H:%M:%S')}~{seq[-1]['t'].strftime('%H:%M:%S')}")
    print("   간격 분포(초:건수, 40 = 40초 이상):", " ".join(f"{k}:{hist[k]}" for k in sorted(hist)))
    print("   간격 | 그룹 | 5장 | 조각(<5) | 덩어리(>5) | 실사용 0(구분자)")
    for gp in GAPS:
        sizes = [sum(usable(p) for p in g) for g in group_line(seq, gp)]
        lumps = sorted((s for s in sizes if s > 5), reverse=True)[:6]
        print(f"   {gp:>3}s | {sum(s > 0 for s in sizes):>4} | {sum(s == 5 for s in sizes):>4} | "
              f"{sum(0 < s < 5 for s in sizes):>4} | {sum(s > 5 for s in sizes):>4} {lumps} | {sum(s == 0 for s in sizes)}")
