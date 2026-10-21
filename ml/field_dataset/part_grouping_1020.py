# -*- coding: utf-8 -*-
"""3차 수집(10-20) — 시각 + 태그 사진 기반 부품 그룹표 생성.

2차 part_grouping.py 와 다른 점:
- "1부품=5장" 전제를 쓰지 않는다(2차 촬영 관행 · 3차는 미확인). 간격·태그 경계만 쓴다.
- 3차에는 결함 태그를 찍은 사진(라벨 "라벨")이 섞여 있다 — 세션 구분자로 간주해
  **태그 사진에서 무조건 새 그룹을 시작**하고, 태그 인접 경계는 시간 간격과 무관하게
  신뢰한다.
- 폐기장 구간(사용자 지시 10-21: 갤럭시 보류 #1~33 · 아이폰 보류 #1~24)은 그룹핑하지
  않는다 — **낱장(사진 1장 = 샘플 1개)으로 전부 학습셋**. origin=폐기장 으로 표에 남긴다.
- 광수(갤럭시) 데이터는 전부 학습(사용자 지시 10-21). 그룹핑은 시도만 한다(어려움 예상).

산출: C:\\data\\field_20261020\\part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261020"
SPLIT_GAP = 15      # 1차 분할 간격(초) — 2차와 동일
TIGHT_GAP = 10      # '확정' 판정에 허용하는 그룹 내부 최대 간격(초) — 2차와 동일

# (패키지, 원본 폴더, 시각 출처, 폐기장 마지막 id, 분할 풀 여부)
# 시각 출처: exif = 원본 EXIF DateTimeOriginal · name = 파일명 YYYYMMDD_HHMMSS
SOURCES = [
    ("labeling_iphone13pro_sungwoo_1020",       "iphone_13pro_sw",  "exif", None, True),
    ("labeling_iphone13pro_sungwoo_boryu_1020", "보류 사진 성우",     "exif", 24,   True),
    ("labeling_galaxy_s25_gs_1020",             "galaxy_s25_gs",    "name", None, False),
    ("labeling_galaxy_s25_gs_boryu_1020",       "보류 사진 갤럭시",   "name", 33,   False),
]
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")   # 샘플로 세지 않는 라벨

def phototime(folder, fname, mode):
    if mode == "name":
        return datetime.strptime(os.path.splitext(fname)[0][:15], "%Y%m%d_%H%M%S")
    ex = Image.open(os.path.join(ROOT, folder, fname))._getexif()
    return datetime.strptime(ex.get(36867) or ex.get(306), "%Y:%m:%d %H:%M:%S")

def usable(p):
    return p["label"] not in NOT_USABLE

all_rows = list(csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig")))
out = os.path.join(ROOT, "part_groups.csv")
f = open(out, "w", encoding="utf-8-sig", newline="")
w = csv.writer(f)
w.writerow(["package", "origin", "분할풀", "part_no", "판정", "사유", "실사용_장수",
            "사진_id(전체)", "실사용_id", "라벨요약", "시작시각", "내부최대간격_s", "앞경계", "뒤경계"])

for pkg, folder, mode, scrap_max, in_pool in SOURCES:
    rows = sorted((r for r in all_rows if r["package"] == pkg), key=lambda r: int(r["id"]))
    seq = [{"id": int(r["id"]), "file": r["file"], "label": r["label"],
            "t": phototime(folder, r["file"], mode)} for r in rows]
    bad_order = sum(1 for a, b in zip(seq, seq[1:]) if b["t"] < a["t"])
    if bad_order:
        print("⚠️ %s: id 순서와 시각 역전 %d곳" % (pkg, bad_order))

    scrap = [p for p in seq if scrap_max and p["id"] <= scrap_max]
    line = [p for p in seq if not (scrap_max and p["id"] <= scrap_max)]

    # 폐기장: 낱장 = 샘플 1개 (사용자 지시 10-21) · 태그/삭제 행은 샘플 아님
    n_scrap_use = 0
    for p in scrap:
        u = usable(p)
        n_scrap_use += u
        w.writerow([pkg, "폐기장", "학습 고정", "폐기장-%d" % p["id"],
                    "낱장(지시 10-21)" if u else "제외(%s)" % p["label"], "", int(u),
                    p["id"], p["id"] if u else "", p["label"],
                    p["t"].strftime("%H:%M:%S"), 0, "-", "-"])

    # 라인: 태그 사진 또는 15초 이상 간격에서 새 그룹
    groups = []
    for p in line:
        gap = (p["t"] - groups[-1][-1]["t"]).total_seconds() if groups and groups[-1] else None
        if not groups or p["label"] == "라벨" or gap >= SPLIT_GAP:
            groups.append([])
        groups[-1].append(p)

    n_sure = n_grp = 0
    sizes = Counter()
    for i, g in enumerate(groups, 1):
        us = [p for p in g if usable(p)]
        internal = max(((g[j]["t"] - g[j - 1]["t"]).total_seconds() for j in range(1, len(g))), default=0)
        prev_hard = i == 1 or g[0]["label"] == "라벨" or \
            (g[0]["t"] - groups[i - 2][-1]["t"]).total_seconds() >= SPLIT_GAP
        next_hard = i == len(groups) or groups[i][0]["label"] == "라벨" or \
            (groups[i][0]["t"] - g[-1]["t"]).total_seconds() >= SPLIT_GAP
        if not us:
            verdict, reasons = "구분자/제외", []
        else:
            reasons = []
            if internal > TIGHT_GAP:
                reasons.append("내부 간격 %.0fs" % internal)
            if not (prev_hard and next_hard):
                reasons.append("경계 약함")
            verdict = "확정" if not reasons else "확인 필요"
            n_grp += 1
            n_sure += verdict == "확정"
            sizes[len(us)] += 1
        lab = ", ".join("%s %d" % kv for kv in Counter(p["label"] for p in us).most_common())
        w.writerow([pkg, "라인", "분할 풀" if in_pool else "학습 고정(지시 10-21)",
                    "%s-%d" % (pkg.split("_")[1], i), verdict, "; ".join(reasons), len(us),
                    " ".join(str(p["id"]) for p in g), " ".join(str(p["id"]) for p in us), lab,
                    g[0]["t"].strftime("%H:%M:%S"), "%.0f" % internal,
                    "태그/15s+" if prev_hard else "약함", "태그/15s+" if next_hard else "약함"])
    print("%s: 폐기장 낱장 %d(실사용 %d) · 라인 그룹 %d(확정 %d · 확인 필요 %d) · 그룹 크기 %s"
          % (pkg, len(scrap), n_scrap_use, n_grp, n_sure, n_grp - n_sure,
             dict(sorted(sizes.items()))))

f.close()
print("저장:", out)
