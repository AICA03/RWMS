# -*- coding: utf-8 -*-
"""5차 수집(10-27) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판).

4차 part_grouping_1022.py 와 같은 방법: 15초 이상 간격에서 1차 분할 → 실사용 5의 배수
그룹은 내부 큰 간격에서 5장 단위 세분 → 실사용 5장 + 내부 ≤10s + 경계 ≥15s 면 '확정'.
태그 컷(라벨 "라벨")은 경계가 아니라 실사용 제외만. 폐기장은 낱장.

5차 고유 사항:
- 아이폰(김대호 촬영) = EXIF 시각. 갤럭시(김광수)·폐기장 = 파일명 시각 (10-28 실측 확인).
- 오버랩(신규 결함)은 아이폰 한 공정에서만 발견 — 분할 때 오버랩 부품 층화 필요(10-28 팀장).
- 수동 보정(FORCE_*·USER_OK)은 아직 비어 있다 — 검수 결과를 여기 쌓는다.

산출: C:\\data\\field_20261027\\part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261027"
SPLIT_GAP = 15
TIGHT_GAP = 10

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("labeling_iphone13_dh_1027", False, True,  "iphone5", ""),
    ("labeling_galaxy25_gs_1027", False, True,  "galaxy5", ""),
    ("labeling_폐기장_1027",       True,  False, "pegi5",   ""),
]
ORIG_DIRS = ("iphone13_dh", "galaxy25_gs", "폐기장")
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {}     # {"labeling_iphone13_dh_1027": {"104"}} 꼴 — 검수 결정을 쌓는다
FORCE_MERGE = {"labeling_iphone13_dh_1027": [   # 10-28 사용자 검수 1차분 — 실사용 합 5 검산 완료
    (20, 25),     # 3b+4 = 5 (14-19 | 20-25 재편)
    (766, 767),   # 118+119 = 5
    (915, 916),   # 143+144a = 5 (915 낱장을 916-920 에 붙임)
    (974, 979),   # 150+151+152 = 5
], "labeling_galaxy25_gs_1027": [   # 10-28 사용자 검수 — 인접 조각 합=5 일괄 20건 (예시 3건 포함 전량 확인)
    (29, 36),     # 5+6
    (52, 58),     # 9+10
    (159, 166),   # 26+27
    (231, 236),   # 38+39
    (349, 355),   # 56+57
    (432, 439),   # 68+69
    (440, 447),   # 70+71
    (482, 487),   # 77+78
    (488, 494),   # 79+80
    (511, 516),   # 84+85
    (517, 522),   # 86+87
    (542, 547),   # 91+92
    (548, 553),   # 93+94
    (554, 560),   # 95+96
    (579, 584),   # 100+101
    (585, 590),   # 102+103
    (657, 663),   # 116+117
    (664, 670),   # 118+119
    (697, 702),   # 124+125
    (767, 775),   # 136+137
    # 10-28 검수 2차분 — 꼬임 구간 재편 (실사용 합 5 검산 완료)
    (66, 71),     # 12b+13a = [66-72]
    (73, 78),     # 13b+14 = [73-79] (#73 기록 컷은 카드 선행 관행대로 머리에)
    (80, 82),     # 15+16a = [80-86]
    (734, 736),   # 130b+131 = [734-741] (#734 기록 컷 머리)
    (643, 645),   # 113+114 = [643-650] — #645 정상→라벨 정정으로 5장 성립 (10-28 검수 3차분)
]}
FORCE_SPLIT = {"labeling_iphone13_dh_1027": [   # 10-28 사용자 검수 1차분
    (19,),             # 그룹3: 14-19 | 20-22 절단
    (265,),            # 그룹41: 261-265 | 266-272 절단
    (920, 926, 932),   # 그룹144(23장): 916-920 | 921-926 | 927-932 | 933-938
], "labeling_galaxy25_gs_1027": [   # 10-28 검수 2차분
    (65,),    # 그룹12: #65(기록 컷) 분리 | 66-70
    (72,),    # 그룹13: 71-72 | 73-77
    (86,),    # 그룹16(9장 꼬임): 82-86 | 87-94
    (733,),   # 그룹130: 728-733 | 734-735
]}
USER_OK = {"labeling_iphone13_dh_1027": {   # 10-28 사용자 검수 1차분
    "3a", "3b+4", "41a", "41b", "118+119", "120",
    "143+144a", "144b", "144c", "144d", "145", "150+151+152",
}, "labeling_galaxy25_gs_1027": {   # 10-28 사용자 검수 — 병합 20건 + 2차분(확인 8·재편 6)
    "5+6", "9+10", "26+27", "38+39", "56+57", "68+69", "70+71", "77+78",
    "79+80", "84+85", "86+87", "91+92", "93+94", "95+96", "100+101",
    "102+103", "116+117", "118+119", "124+125", "136+137",
    "3", "4", "17", "62", "63", "64", "65", "129",          # 그대로 확인(라벨 정정 3건 포함)
    "12b+13a", "13b+14", "15+16a", "16b", "130a", "130b+131",  # 꼬임 재편
    "113+114",   # 3차분 — #645 라벨 정정 후 병합
}}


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
    for cuts in FORCE_SPLIT.get(pkg, []):   # 수동 절단 — 번호는 base+a/b/c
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
    # 구조 확정 1패스: 양옆이 5장이면 경계 오류가 불가능 (10-23 도입, 1부품=5비드 관행 전제)
    use_counts = [sum(1 for p in g if usable(p)) for g in final]
    def neighbor5(idx):
        prv = next((use_counts[j] for j in range(idx - 1, -1, -1) if use_counts[j] > 0), 5)
        nxt = next((use_counts[j] for j in range(idx + 1, len(final)) if use_counts[j] > 0), 5)
        return prv == 5 and nxt == 5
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
