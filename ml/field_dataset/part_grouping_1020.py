# -*- coding: utf-8 -*-
"""3차 수집(10-20) — 시각 기반 부품 그룹표 생성 (1부품=5비드 판).

사용자 확인(10-21)으로 정해진 전제:
- 3차도 **1부품 = 5비드** 촬영 관행이다(성우 라인은 구분 가능).
- 태그 사진(라벨 "라벨")은 부품 경계가 아니다 — 부품 중간에도 끼어드는 클래스 표시
  컷이므로 **경계로 쓰지 않고** 실사용에서만 제외한다(2차와 동일한 취급).
  ※ 첫 판(태그=경계)은 git 이력(95a3cc0)에 있다 — 1부품 5비드가 깨져 폐기.
- 폐기장(갤럭시 보류 #1~33 · 아이폰 보류 #1~24)은 기기 교차 촬영이라 그룹핑하지 않고
  **낱장 샘플로 전부 학습**. 교차 촬영은 폐기장뿐 — 라인은 교차가 없다(누설 없음).
- 광수(갤럭시) 라인도 1부품 5비드로 찍었으나 **비드 순서가 뒤죽박죽**이라 그룹을
  신뢰할 수 없다 → 전부 학습 고정이므로 그룹은 **참고용**으로만 남긴다.

방법(2차 part_grouping.py 와 동일): 15초 이상 간격에서 1차 분할 → 실사용 5의 배수
(10·15…) 그룹은 내부 최대 간격에서 5장 단위 세분 → 실사용 5장 + 내부 간격 ≤10s +
양쪽 경계 ≥15s 면 '확정', 아니면 '확인 필요'.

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

def group_line(line):
    """2차와 동일: 15초 분할 → 실사용 5의 배수 그룹은 큰 간격에서 5장 단위 세분."""
    if not line:
        return []
    groups = [[line[0]]]
    for a, b in zip(line, line[1:]):
        if (b["t"] - a["t"]).total_seconds() >= SPLIT_GAP:
            groups.append([])
        groups[-1].append(b)
    final = []
    for g in groups:
        n = sum(1 for p in g if usable(p))
        if n > 5 and n % 5 == 0:
            k = n // 5
            gaps = sorted(range(1, len(g)),
                          key=lambda i: (g[i]["t"] - g[i - 1]["t"]).total_seconds(), reverse=True)
            cuts = sorted(gaps[:k - 1])
            parts, prev = [], 0
            for c in cuts + [len(g)]:
                parts.append(g[prev:c]); prev = c
            if all(sum(1 for p in part if usable(p)) == 5 for part in parts):
                final.extend(parts); continue
        final.append(g)
    return final

all_rows = list(csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig")))
out = os.path.join(ROOT, "part_groups.csv")
f = open(out, "w", encoding="utf-8-sig", newline="")
w = csv.writer(f)
w.writerow(["package", "origin", "분할풀", "part_no", "판정", "사유", "실사용_장수",
            "사진_id(전체)", "실사용_id", "라벨요약", "시작시각", "내부최대간격_s", "앞경계_s", "뒤경계_s"])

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

    final = group_line(line)
    n_sure = n_grp = 0
    sizes = Counter()
    for i, g in enumerate(final, 1):
        us = [p for p in g if usable(p)]
        internal = max(((g[j]["t"] - g[j - 1]["t"]).total_seconds() for j in range(1, len(g))), default=0)
        prev_gap = (g[0]["t"] - final[i - 2][-1]["t"]).total_seconds() if i > 1 else 9999
        next_gap = (final[i][0]["t"] - g[-1]["t"]).total_seconds() if i < len(final) else 9999
        if not us:
            verdict, reasons = "구분자/제외", []
        else:
            reasons = []
            if len(us) != 5:
                reasons.append("실사용 %d장" % len(us))
            if internal > TIGHT_GAP:
                reasons.append("내부 간격 %.0fs" % internal)
            if min(prev_gap, next_gap) < SPLIT_GAP:
                reasons.append("경계 %.0fs" % min(prev_gap, next_gap))
            verdict = "확정" if not reasons else "확인 필요"
            if not in_pool:
                verdict += "(참고용 — 순서 뒤섞임·전부 학습)"
            n_grp += 1
            n_sure += verdict.startswith("확정")
            sizes[len(us)] += 1
        lab = ", ".join("%s %d" % kv for kv in Counter(p["label"] for p in us).most_common())
        w.writerow([pkg, "라인", "분할 풀" if in_pool else "학습 고정(지시 10-21)",
                    "%s-%d" % (pkg.split("_")[1], i), verdict, "; ".join(reasons), len(us),
                    " ".join(str(p["id"]) for p in g), " ".join(str(p["id"]) for p in us), lab,
                    g[0]["t"].strftime("%H:%M:%S"), "%.0f" % internal,
                    "%.0f" % prev_gap if prev_gap < 9999 else "-",
                    "%.0f" % next_gap if next_gap < 9999 else "-"])
    print("%s: 폐기장 낱장 %d(실사용 %d) · 라인 그룹 %d(확정 %d · 확인 필요 %d) · 실사용 크기 %s"
          % (pkg, len(scrap), n_scrap_use, n_grp, n_sure, n_grp - n_sure,
             dict(sorted(sizes.items()))))

f.close()
print("저장:", out)
