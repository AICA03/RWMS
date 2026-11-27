# -*- coding: utf-8 -*-
"""'확인 필요' 그룹의 사진별 간격·라벨을 한 줄로 찍는다 — 병합·절단 지점을 정할 때 본다 (읽기 전용).

  python grouping_detail.py <차수 폴더> <라벨 CSV> <package=원본폴더,...>

출력 예: iphone9sw-57 [실사용 9장 · 내부 간격 19s] 앞 1721s 뒤 21s
           #337정 +5 #338T +4 #339용 +5 #340정 +4 #341정 +2 #342정 +19 #343정 ...
(+N = 앞 사진과의 간격 초 · 정/T/기/용/크/볼/X/N = 정상/태그/기공/용락/크랙/과볼록/삭제 요망/비드 아님)
조각 둘의 실사용 합이 5이고, 비드 다섯 자리(모양)가 1→5 순서로 이어지면 같은 부품이다 — 검수 시트 사진으로 확인한다.
"""
import csv
import os
import sys
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT, LABELS = sys.argv[1], sys.argv[2]
ORIG = dict(kv.split("=") for kv in sys.argv[3].split(","))
SHORT = {"정상": "정", "라벨": "T", "기공": "기", "용락": "용", "크레이터 크랙": "크", "과볼록": "볼",
         "삭제 요망": "X", "비드가 아닌 것": "N"}

labels = {}
for r in csv.DictReader(open(os.path.join(ROOT, LABELS), encoding="utf-8-sig")):
    labels[(r["package"], int(r["id"]))] = r
groups = list(csv.DictReader(open(os.path.join(ROOT, "part_groups.csv"), encoding="utf-8-sig")))


def t_of(pkg, i):
    ex = Image.open(os.path.join(ROOT, ORIG[pkg], labels[(pkg, i)]["file"]))._getexif() or {}
    v = ex.get(36867) or ex.get(306)
    return datetime.strptime(v, "%Y:%m:%d %H:%M:%S") if v else None


for g in groups:
    if "확인 필요" not in g["판정"]:
        continue
    pkg = g["package"]
    out, prev = [], None
    for i in [int(x) for x in g["사진_id(전체)"].split()]:
        t = t_of(pkg, i) or (prev + timedelta(seconds=1))
        gap = "" if prev is None else "+%d " % (t - prev).total_seconds()
        out.append("%s#%d%s" % (gap, i, SHORT.get(labels[(pkg, i)]["label"], "?")))
        prev = t
    print(f"{g['part_no']} [{g['사유']}] 앞 {g['앞경계_s']}s 뒤 {g['뒤경계_s']}s  실사용 {g['실사용_장수']}")
    print("    " + " ".join(out))
