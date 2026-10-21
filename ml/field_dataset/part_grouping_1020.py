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

# (패키지, 원본 폴더, 시각 출처, 폐기장 마지막 id, 분할 풀 여부, part_no 접두사)
# 접두사는 패키지마다 달라야 한다 — 본/보류가 같은 "iphone13pro-N"을 쓰면 분할 때 충돌.
SOURCES = [
    ("labeling_iphone13pro_sungwoo_1020",       "iphone_13pro_sw",  "exif", None, True,  "iphone13pro"),
    ("labeling_iphone13pro_sungwoo_boryu_1020", "보류 사진 성우",     "exif", 24,   True,  "iphone13pro_br"),
    ("labeling_galaxy_s25_gs_1020",             "galaxy_s25_gs",    "name", None, False, "galaxy"),
    ("labeling_galaxy_s25_gs_boryu_1020",       "보류 사진 갤럭시",   "name", 33,   False, "galaxy_br"),
]
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")   # 샘플로 세지 않는 라벨

# ── 수동 보정 (10-21 사용자 검수) ──
# 병합: 두 그룹에 속한 id 하나씩. 번호는 병합 전 순번을 유지한 채 "33+34" 꼴로 합쳐진다(2차 방식).
FORCE_MERGE = {"labeling_iphone13pro_sungwoo_1020": [
    (181, 184),   # main-33+34 — 태그 처리 16s 틈 분리, 실사용 2+3=5 (경계에 삭제 컷 없음·구도 연속)
    (701, 702),   # main-122+123 — 같은 패턴, 경계에서 IMG_5568 삭제됨
    (750, 751),   # main-131+132 — 38s 공백 = IMG_5618~5620 3컷 즉석 삭제·재촬영
]}
# 검수 확정: 사용자가 시트로 직접 확인한 범위. 숫자 이름은 병합 전 순번 기준.
# 10-21 1차: main-29까지 + 병합 3건. 10-21 2차: 시트 2번까지(39~102, 87은 중복 컷 삭제 포함).
USER_OK = {"labeling_iphone13pro_sungwoo_1020":
           {str(n) for n in range(1, 30)} | {"33+34", "122+123", "131+132"}
           | {"39", "40", "41", "44", "45", "49", "82", "87", "90", "91", "98", "102"}
           | {"139", "140", "141"}   # 10-21 3차: 시트 재생성 후 2번 시트
           | {"92", "102", "103", "120", "121"}}  # 10-22: 전체 컷 #518·#574 포함 확정 포함

# ── 전체 컷 3장 보류 (10-21 밤 사용자) ──
# #518·#574·#781(부품 전체 와이드 컷)을 "포함하면 5장씩 딱 맞는다" — 포함 가정으로
# 그룹핑하되, 이 세 장이 든 그룹은 10-22 오전 사용자 확인 전까지 확정하지 않는다.
# #781은 라벨러가 삭제 요망 처리한 상태라 포함 가정용으로만 실사용 취급한다(라벨 미변경).
PENDING_INCLUDE = {("labeling_iphone13pro_sungwoo_1020", 781)}
# 10-22: #518(그룹92)·#574(그룹102)는 사용자 확인으로 포함 확정 — 보류는 #781(그룹137)만 남음.
PENDING_IDS = {"labeling_iphone13pro_sungwoo_1020": {781}}
PENDING_VERDICT = "보류(전체컷 포함 가정 — 10-22 확인 예정)"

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

for pkg, folder, mode, scrap_max, in_pool, code in SOURCES:
    rows = sorted((r for r in all_rows if r["package"] == pkg), key=lambda r: int(r["id"]))
    seq = [{"id": int(r["id"]), "file": r["file"], "label": r["label"],
            "t": phototime(folder, r["file"], mode)} for r in rows]
    for p in seq:
        if (pkg, p["id"]) in PENDING_INCLUDE:
            p["label"] = "(포함 가정)"   # 실사용으로 집계되게 — merged_labels 는 건드리지 않음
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
        w.writerow([pkg, "폐기장", "학습 고정", "%s-폐기장-%d" % (code, p["id"]),
                    "낱장(지시 10-21)" if u else "제외(%s)" % p["label"], "", int(u),
                    p["id"], p["id"] if u else "", p["label"],
                    p["t"].strftime("%H:%M:%S"), 0, "-", "-"])

    final = group_line(line)
    names = [str(n) for n in range(1, len(final) + 1)]
    for a_id, b_id in FORCE_MERGE.get(pkg, []):
        ia = next(i for i, g in enumerate(final) if any(p["id"] == a_id for p in g))
        ib = next(i for i, g in enumerate(final) if any(p["id"] == b_id for p in g))
        ia, ib = min(ia, ib), max(ia, ib)
        merged_g = []
        for g in final[ia:ib + 1]:
            merged_g.extend(g)
        names[ia] = "+".join(names[ia:ib + 1])
        final[ia] = merged_g
        del final[ia + 1:ib + 1]
        del names[ia + 1:ib + 1]
    ok_names = USER_OK.get(pkg, set())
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
            if names[i - 1] in ok_names:
                verdict = "확정(검수 10-21)"
            if any(p["id"] in PENDING_IDS.get(pkg, ()) for p in g):
                verdict = PENDING_VERDICT
            if not in_pool:
                verdict += "(참고용 — 순서 뒤섞임·전부 학습)"
            n_grp += 1
            n_sure += verdict.startswith("확정")
            sizes[len(us)] += 1
        lab = ", ".join("%s %d" % kv for kv in Counter(p["label"] for p in us).most_common())
        w.writerow([pkg, "라인", "분할 풀" if in_pool else "학습 고정(지시 10-21)",
                    "%s-%s" % (code, names[i - 1]), verdict, "; ".join(reasons), len(us),
                    " ".join(str(p["id"]) for p in g), " ".join(str(p["id"]) for p in us), lab,
                    g[0]["t"].strftime("%H:%M:%S"), "%.0f" % internal,
                    "%.0f" % prev_gap if prev_gap < 9999 else "-",
                    "%.0f" % next_gap if next_gap < 9999 else "-"])
    print("%s: 폐기장 낱장 %d(실사용 %d) · 라인 그룹 %d(확정 %d · 확인 필요 %d) · 실사용 크기 %s"
          % (pkg, len(scrap), n_scrap_use, n_grp, n_sure, n_grp - n_sure,
             dict(sorted(sizes.items()))))

f.close()
print("저장:", out)
