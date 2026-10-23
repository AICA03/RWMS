# -*- coding: utf-8 -*-
"""4차 수집(10-22) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판).

3차 part_grouping_1020.py 와 같은 방법: 15초 이상 간격에서 1차 분할 → 실사용 5의 배수
그룹은 내부 큰 간격에서 5장 단위 세분 → 실사용 5장 + 내부 ≤10s + 경계 ≥15s 면 '확정'.
태그 컷(라벨 "라벨")은 경계가 아니라 실사용 제외만(3차 확정 전제). 폐기장은 낱장.

4차 고유 사항:
- 아이폰(김대호 촬영) = EXIF 시각. 갤럭시(김광수) = 파일명 시각.
- **갤럭시도 분할 풀 후보다** (10-23 사용자 확정): 4차는 광수가 순서를 신경 써서 촬영
  — 3차의 "참고용" 처리를 물려받지 않는다.
- 수동 보정(FORCE_*·USER_OK)은 아직 비어 있다 — 검수 결과를 여기 쌓는다.

산출: C:\data\field_20261022\part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261022"
SPLIT_GAP = 15
TIGHT_GAP = 10

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("labeling_iphone13_dh_1022",   False, True,  "iphone13dh", ""),
    ("labeling_galaxy_s25_gs_1022", False, True,  "galaxy4",    ""),
    ("labeling_pegijang_1022",      True,  False, "pegi",       ""),
]
ORIG_DIRS = ("iphone13_dh", "galaxy_s25_gs", "폐기장")
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {"labeling_iphone13_dh_1022": {"104"}}   # 4장 부품 — 학습셋 투입 (10-23 사용자 결정)
FORCE_MERGE = {"labeling_galaxy_s25_gs_1022": [   # 10-23 사용자 검수 — 실사용 합 5 검산 완료
    (95, 100),   # galaxy4-19+20+21 = 5
    (119, 121),   # galaxy4-25+26 = 5
    (124, 127),   # galaxy4-27+28+29 = 5
    (138, 141),   # galaxy4-32+33 = 5
    (154, 158),   # galaxy4-36+37 = 5
    (160, 165),   # galaxy4-38+39+40 = 5
    (169, 171),   # galaxy4-42+43+44 = 5
    (197, 200),   # galaxy4-48+49 = 5
    (221, 224),   # galaxy4-53+54 = 5
    (240, 242),   # galaxy4-58+59 = 5
    (252, 256),   # galaxy4-61+62 = 5
    (266, 270),   # galaxy4-65+66+67 = 5
    (286, 287),   # galaxy4-70+71 = 5
    (292, 298),   # galaxy4-72+73 = 5
    (335, 337),   # galaxy4-81+82 = 5
    (347, 352),   # galaxy4-84+85 = 5
    (354, 356),   # galaxy4-86+87 = 5
    (366, 371),   # galaxy4-90+91+92 = 5
    (409, 414),   # galaxy4-100+101 = 5 (10-23 검수 2차분)
    (429, 432),   # galaxy4-105+106 = 5 (10-23 검수 2차분)
    (499, 504),   # galaxy4-120+121 = 5 (10-23 검수 2차분)
    (509, 513),   # galaxy4-124+125 = 5 (10-23 검수 2차분)
    (529, 533),   # galaxy4-129+130 = 5 (10-23 검수 2차분)
    (557, 561),   # galaxy4-135+136 = 5 (10-23 검수 2차분)
    (259, 263),   # galaxy4-63+64 = 5 — #259 라벨 교정(10-23)으로 성립
], "labeling_iphone13_dh_1022": [   # 10-23 사용자 검수
    (2, 9),   # iphone13dh-2+3+4+5 = 5 (10-23 검수)
    (36, 39),   # iphone13dh-10+11 = 5 (10-23 검수)
    (42, 45),   # iphone13dh-12+13 = 5 (10-23 검수)
    (1088, 1092),   # iphone13dh-192b+193 = 5 — 절단(1087|1088) 후 병합 (10-23 사용자 확정)
]}
FORCE_SPLIT = {"labeling_iphone13_dh_1022": [(147, 154), (1087,)]}   # g30(11장) 가그룹 절단: [146~147][148~154][155~159] — 30b·30c 는 가그룹(검수 전), #146 귀속 미정
# 10-23 사용자 검수 1·2차분: 단일 30 + 병합 25 (63+64는 #259 라벨 교정으로 해소)
USER_OK = {"labeling_galaxy_s25_gs_1022": {"4", "6", "7", "9", "16", "19+20+21", "25+26", "27+28+29", "32+33", "36+37", "38+39+40", "42+43+44", "45", "46", "47", "48+49", "53+54", "55", "58+59", "61+62", "65+66+67", "68", "70+71", "72+73", "74", "75", "79", "81+82", "84+85", "86+87", "88", "90+91+92", "97", "98", "99", "103", "112", "113", "117", "118", "119", "126", "131", "137", "138", "139", "140", "100+101", "105+106", "120+121", "124+125", "129+130", "135+136", "50", "63+64"},
           # 10-23 아이폰 검수 1차분 (32는 #168 삭제, 35는 #188 삭제 교정 후 5장)
           "labeling_iphone13_dh_1022": {"8", "9", "19", "20", "27", "32", "35", "39", "40", "52", "53", "54", "55", "57", "58", "2+3+4+5", "10+11", "12+13", "31", "105", "191", "194", "195", "30b", "30c", "192a", "192b+193"}}


def phototime(fname):
    if fname.startswith("2026"):
        return datetime.strptime(os.path.splitext(fname)[0][:15], "%Y%m%d_%H%M%S")
    ex = Image.open(FILE_INDEX[fname])._getexif()
    return datetime.strptime(ex.get(36867) or ex.get(306), "%Y:%m:%d %H:%M:%S")


def usable(p):
    return p["label"] not in NOT_USABLE


def group_line(line, no_subdiv=frozenset()):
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
        if n > 5 and n % 5 == 0 and not any(p["id"] in no_subdiv for p in g):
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

for pkg, is_scrap, in_pool, code, suffix in SOURCES:
    rows = sorted((r for r in all_rows if r["package"] == pkg), key=lambda r: int(r["id"]))
    seq = [{"id": int(r["id"]), "file": r["file"], "label": r["label"],
            "t": phototime(r["file"])} for r in rows]
    seq.sort(key=lambda p: (p["t"], p["id"]))
    bad = sum(1 for a, b in zip(seq, seq[1:]) if b["t"] < a["t"])
    if bad:
        print(f"⚠️ {pkg}: 시각 역전 {bad}곳")

    if is_scrap:
        for p in seq:
            u = usable(p)
            w.writerow([pkg, "폐기장", "학습 고정", f"{code}-{p['id']}",
                        "낱장" if u else f"제외({p['label']})", "", int(u),
                        p["id"], p["id"] if u else "", p["label"],
                        p["t"].strftime("%H:%M:%S"), 0, "-", "-"])
        continue

    split_ids = frozenset(i for cuts in FORCE_SPLIT.get(pkg, []) for i in cuts)
    final = group_line(seq, no_subdiv=split_ids)
    names = [str(n) for n in range(1, len(final) + 1)]
    for cuts in FORCE_SPLIT.get(pkg, []):   # 수동 절단 — 1020판과 동일, 번호는 base+a/b/c
        gi = next(i for i, g in enumerate(final) if any(p["id"] == cuts[0] for p in g))
        g = final[gi]
        parts, prev = [], 0
        for c in sorted(cuts):
            k = next(j for j, p in enumerate(g) if p["id"] == c) + 1
            parts.append(g[prev:k]); prev = k
        parts.append(g[prev:])
        base = names[gi]
        final[gi:gi + 1] = parts
        names[gi:gi + 1] = [base + chr(ord("a") + j) for j in range(len(parts))]
    for a_id, b_id in FORCE_MERGE.get(pkg, []):
        ia = next(i for i, g in enumerate(final) if any(p["id"] == a_id for p in g))
        ib = next(i for i, g in enumerate(final) if any(p["id"] == b_id for p in g))
        ia, ib = min(ia, ib), max(ia, ib)
        mg = [p for g in final[ia:ib + 1] for p in g]
        names[ia] = "+".join(names[ia:ib + 1])
        final[ia] = mg
        del final[ia + 1:ib + 1]; del names[ia + 1:ib + 1]
    ok_names = USER_OK.get(pkg, set())
    n_sure = n_grp = 0
    sizes = Counter()
    # 구조 확정 1패스: 그룹별 실사용 수 (양옆이 5장이면 경계 오류가 불가능 — 경계가 밀리면
    # 한쪽 4장·한쪽 6장이 되므로. 10-23 도입, 1부품=5비드 관행 전제)
    use_counts = [sum(1 for p in g if usable(p)) for g in final]
    def neighbor5(idx):
        prv = next((use_counts[j] for j in range(idx - 1, -1, -1) if use_counts[j] > 0), 5)
        nxt = next((use_counts[j] for j in range(idx + 1, len(final)) if use_counts[j] > 0), 5)
        return prv == 5 and nxt == 5
    pending_rows = []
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
            if (verdict == "확인 필요" and len(us) == 5 and neighbor5(i - 1)
                    and names[i - 1].isdigit()):   # 수동 절단 산물(a/b/c)은 가그룹 — 구조 확정 제외
                verdict = "확정(구조)"   # 양옆 5장 → 경계 오류 불가
            if names[i - 1] in ok_names:
                verdict = "확정(검수)"
            if names[i - 1] in TRAIN_ONLY.get(pkg, set()):
                verdict = "확정(검수·학습 고정)"
            verdict += suffix
            n_grp += 1
            n_sure += verdict.startswith("확정")
            sizes[len(us)] += 1
        lab = ", ".join("%s %d" % kv for kv in Counter(p["label"] for p in us).most_common())
        pool = "학습 고정" if (not in_pool or names[i - 1] in TRAIN_ONLY.get(pkg, set())) else "분할 풀"
        w.writerow([pkg, "라인", pool, f"{code}-{names[i-1]}",
                    verdict, " · ".join(reasons), len(us),
                    " ".join(str(p["id"]) for p in g), " ".join(str(p["id"]) for p in us),
                    lab, g[0]["t"].strftime("%H:%M:%S"), round(internal),
                    "-" if prev_gap == 9999 else round(prev_gap),
                    "-" if next_gap == 9999 else round(next_gap)])
    print(f"{pkg}: 그룹 {n_grp} (확정 {n_sure} · 확인 필요 {n_grp - n_sure}) · 실사용 크기 분포 {dict(sorted(sizes.items()))}")

f.close()
print("산출:", out)
